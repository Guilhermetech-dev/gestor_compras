import os
import json
import time
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

def extrair_dados_nota(file_bytes, mime_type):
    """Envia a imagem/PDF para a Gemini AI extrair itens e preços, com retentativa automática em caso de oscilação nos servidores."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Chave GEMINI_API_KEY não configurada no arquivo .env ou na interface.")

    client = genai.Client(api_key=api_key)

    prompt = """
    Você é um assistente de compras especialista em produtos descartáveis e embalagens.
    Analise a imagem ou PDF do orçamento/carrinho e extraia todos os itens listados.

    Para cada produto, retorne:
    1. codigo_fornecedor: Código do item na nota (se houver, ex: '5405', '2380'). Se não houver, deixe "".
    2. descricao_original: Descrição exatamente como está na nota.
    3. produto_padronizado: Nome limpo, genérico, em CAIXA ALTA, padronizado em Português para permitir comparação entre concorrentes. Ex:
       - "TAMPA COPO PP 770ML TRANSP. LISO C/500 ULTRA" -> "TAMPA COPO PP 770ML"
       - "COPO PLAST 500ML PP TR LISO 20X50 UL.." -> "COPO PLASTICO PP 500ML"
       - "KIT POTE PP 500ML REDONDO C/300 ULTRA D" -> "KIT POTE PP 500ML REDONDO"
    4. unidade: Unidade de medida (CX, FD, UN, PC, etc.).
    5. preco: Preço final do item (número float com ponto decimal, ex: 76.50).

    Retorne APENAS um JSON válido como lista de objetos:
    [
        {
            "codigo_fornecedor": "5405",
            "descricao_original": "TAMPA COPO PP 770ML TRANSP.",
            "produto_padronizado": "TAMPA COPO PP 770ML",
            "unidade": "CX",
            "preco": 76.50
        }
    ]
    """

    content_part = types.Part.from_bytes(data=file_bytes, mime_type=mime_type)
    
    # Modelos e retentativas para garantir resiliência
    modelos_para_testar = ["gemini-3.6-flash", "gemini-1.5-flash"]
    max_tentativas = 3
    ultimo_erro = None

    for modelo in modelos_para_testar:
        for tentativa in range(1, max_tentativas + 1):
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=[content_part, prompt],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json"
                    )
                )
                raw = response.text.strip()
                if raw.startswith("```json"):
                    raw = raw[7:]
                if raw.startswith("```"):
                    raw = raw[3:]
                if raw.endswith("```"):
                    raw = raw[:-3]
                
                return json.loads(raw.strip())

            except Exception as err:
                ultimo_erro = err
                # Se for erro de servidor ocupado (503/UNAVAILABLE), aguarda e tenta novamente
                if "503" in str(err) or "UNAVAILABLE" in str(err):
                    time.sleep(2 * tentativa)
                    continue
                else:
                    break

    raise RuntimeError(f"O servidor do Google está temporariamente sobrecarregado. Aguarde alguns segundos e clique em processar novamente. Detalhes: {ultimo_erro}")