from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import openpyxl
import requests
import json
import re
import os
import io
from db import init_db, save_example, get_examples, save_pattern, get_patterns, log_correction

app = Flask(__name__, static_folder='static')
CORS(app)

init_db()

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "google/gemini-2.5-flash-lite"

BASE_PROMPT = """Extrai informação de um endereço português em formato livre.

Endereço: "{address}"
Código Postal alternativo: "{postal}"

Responde APENAS em JSON puro, sem markdown, sem texto extra:
{{"cep": "XXXX-XXX", "rua": "nome da via", "numero": "número", "confianca": "alta ou baixa"}}

REGRAS:

CEP:
- Formato XXXX-XXX (4 dígitos, hífen, 3 dígitos). Se não estiver no endereço, usa o Código Postal alternativo. Se não houver, deixa vazio.

RUA:
- Apenas o nome da via: Rua, Av, Avenida, Praça, Largo, Travessa, Alameda, Praceta, Via, Estrada, Beco, Calçada, Passeio, etc.
- SEM número, SEM andar, SEM fração, SEM bairro, SEM empresa, SEM texto entre parênteses.

NÚMERO (seguir por prioridade):
1. O número de porta é o que vem imediatamente após o nome da via.
2. Se o número aparecer ANTES do nome da via (ex: "6 Rua da Certeira") → esse é o número.
3. Prefixos válidos: nº, n°, N°, Nº, nr., n., N, n: — extrair só o número após o prefixo.
4. Letra colada ao número SEM espaço = fração comercial, manter (ex: 44C, 19A, 3A, 18B).
5. "Loja X", "Porta X" ou "Lote X" sem número anterior = X é o número.
6. Se já existe número e aparece "armazém X", "loja X" ou "lote X" depois = ignorar o X.
7. Formato porta-andar com hífen: "6-10" = porta 6, andar 10 → fica só "6".
8. Dois números separados por espaço: "8 8B" → fica o primeiro "8".
9. IGNORAR: andares (1º 2º 8º), esq/dto/esquerdo/direito/fte/frente, piso, apto, bloco, edifício, bairro, parênteses, frações com ponto (3.04), R/C.
10. SN ou S/N = sem número → deixa vazio.

CONFIANÇA:
- "alta": endereço claro, CEP encontrado, número claro
- "baixa": endereço ambíguo, sem CEP, sem número claro, ou formato muito incomum

Exemplos fixos:
- "6 Rua da Certeira, 1990-018" → {{"cep":"1990-018","rua":"Rua da Certeira","numero":"6","confianca":"alta"}}
- "Av Dom João II lote 42, 1900-018" → {{"cep":"1900-018","rua":"Av Dom João II","numero":"42","confianca":"alta"}}
- "Rua Actor António Silva, Nº 9, 3º, 2625-013" → {{"cep":"2625-013","rua":"Rua Actor António Silva","numero":"9","confianca":"alta"}}
- "Av Infante Dom Henrique 286 armazém 5, 1800-220" → {{"cep":"1800-220","rua":"Av Infante Dom Henrique","numero":"286","confianca":"alta"}}
- "Passeio Neptuno loja 19A, 1990-193" → {{"cep":"1990-193","rua":"Passeio Neptuno","numero":"19A","confianca":"alta"}}
- "Rua cidade de São Paulo#6-10esq, 2685-190" → {{"cep":"2685-190","rua":"Rua cidade de São Paulo","numero":"6","confianca":"alta"}}
- "Rua Horta de Bacelos, SN, 2690-390" → {{"cep":"2690-390","rua":"Rua Horta de Bacelos","numero":"","confianca":"alta"}}
{learned_examples}"""


def build_prompt(address, postal, api_key):
    examples = get_examples(limit=20)
    learned = ""
    if examples:
        learned = "\nExemplos aprendidos de correções reais:\n"
        for ex in examples:
            learned += f'- "{ex["input"]}" → {{"cep":"{ex["cep"]}","rua":"{ex["rua"]}","numero":"{ex["numero"]}","confianca":"alta"}}\n'
    return BASE_PROMPT.format(address=address, postal=postal, learned_examples=learned)


def call_ai(address, postal, api_key):
    prompt = build_prompt(address, postal, api_key)
    response = requests.post(
        OPENROUTER_API_URL,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        },
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": 150
        },
        timeout=30
    )
    response.raise_for_status()
    data = response.json()
    text = data["choices"][0]["message"]["content"]
    clean = re.sub(r'```json|```', '', text).strip()
    parsed = json.loads(clean)

    parts = [parsed.get("cep",""), parsed.get("rua",""), parsed.get("numero","")]
    normalized = " ".join(p for p in parts if p).strip()
    confianca = parsed.get("confianca", "alta")

    # Auto-save high confidence results as patterns
    if confianca == "alta" and normalized:
        save_pattern(address, parsed.get("cep",""), parsed.get("rua",""), parsed.get("numero",""))

    return {
        "normalized": normalized,
        "cep": parsed.get("cep",""),
        "rua": parsed.get("rua",""),
        "numero": parsed.get("numero",""),
        "confianca": confianca
    }


@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/manifest.json")
def manifest():
    return send_from_directory("static", "manifest.json")

@app.route("/sw.js")
def sw():
    return send_from_directory("static", "sw.js")


@app.route("/api/process", methods=["POST"])
def process():
    api_key = request.headers.get("X-Api-Key", "")
    if not api_key:
        return jsonify({"error": "API key obrigatória"}), 401

    file = request.files.get("file")
    if not file:
        return jsonify({"error": "Ficheiro obrigatório"}), 400

    wb = openpyxl.load_workbook(file)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))

    results = []
    for i, row in enumerate(rows[1:], 2):
        address = str(row[4]) if len(row) > 4 and row[4] else ""
        postal = str(row[5]) if len(row) > 5 and row[5] else ""

        if not address and not postal:
            results.append({
                "linha": i,
                "original": "",
                "postal_col": "",
                "normalized": "",
                "cep": "", "rua": "", "numero": "",
                "confianca": "alta",
                "row_data": list(row)
            })
            continue

        try:
            result = call_ai(address, postal, api_key)
            results.append({
                "linha": i,
                "original": address,
                "postal_col": postal,
                **result,
                "row_data": list(row)
            })
        except Exception as e:
            results.append({
                "linha": i,
                "original": address,
                "postal_col": postal,
                "normalized": "",
                "cep": "", "rua": "", "numero": "",
                "confianca": "baixa",
                "error": str(e),
                "row_data": list(row)
            })

    return jsonify({"results": results, "total": len(results)})


@app.route("/api/correct", methods=["POST"])
def correct():
    data = request.json
    original = data.get("original", "")
    cep = data.get("cep", "")
    rua = data.get("rua", "")
    numero = data.get("numero", "")
    normalized = f"{cep} {rua} {numero}".strip()

    if original and normalized:
        save_example(original, cep, rua, numero)
        log_correction(original, normalized)

    return jsonify({"ok": True, "saved": normalized})


@app.route("/api/export", methods=["POST"])
def export():
    data = request.json
    results = data.get("results", [])
    original_name = data.get("filename", "resultado")

    wb = openpyxl.Workbook()
    ws = wb.active

    # Headers
    ws.append(["Pre Driver", "Label", "Barcode", "Company",
                "Address Claims", "Lastmile Postal Code",
                "Location - Lastmile (Planned)", "Order Status",
                "Endereço Normalizado"])

    for r in results:
        row = r.get("row_data", [])
        while len(row) < 8:
            row.append("")
        row = list(row[:8])
        row.append(r.get("normalized", ""))
        ws.append(row)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    from flask import Response
    return Response(
        output.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={original_name}_normalizado.xlsx"}
    )


@app.route("/api/stats", methods=["GET"])
def stats():
    examples = get_examples(limit=1000)
    patterns = get_patterns(limit=1000)
    return jsonify({
        "examples_learned": len(examples),
        "patterns_auto": len(patterns)
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
