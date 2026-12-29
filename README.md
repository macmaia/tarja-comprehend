# tarja-comprehend

**EN** · Amazon Comprehend-compatible PII detection for Brazilian IDs in Portuguese text, powered by
[tarja](https://github.com/macmaia/tarja). Same call names, same response JSON as boto3's Comprehend client,
so you swap one line and you're done.

**PT** · Detecta PII brasileira em texto em português e responde no formato do Amazon Comprehend, usando o
[tarja](https://github.com/macmaia/tarja) por baixo. Os nomes das chamadas e o JSON são os mesmos do cliente
Comprehend do boto3. Na prática, você troca uma linha.

> Alpha. The API may still change before 1.0. / Alpha. A API ainda pode mudar antes da 1.0.

## why / por quê

**EN** · Comprehend only does PII in English and Spanish, and there's no plugin hook, so you can't fork it
or bolt detectors on. This package answers Comprehend's PII calls w/ tarja's 17 Brazilian IDs (CPF, CNPJ
incl. the alphanumeric one, CNS, CNJ case numbers and more), checked by check digit. No keyword needed near
the number, so "manda pro 123.456.789-09" gets caught too. For en/es text it can call Comprehend as well and
merge both.

**PT** · PII no Comprehend é só inglês e espanhol. E não tem plugin, então não dá p/ pendurar detector nele.
Aqui as chamadas de PII do Comprehend são respondidas com os 17 identificadores brasileiros do tarja
(CPF, CNPJ, CNS, número de processo do CNJ...), todos validados pelo dígito verificador. Não precisa de
palavra-chave do lado, "manda pro 123.456.789-09" já é pego. Se o texto for en/es, dá p/ chamar o
Comprehend também e juntar os dois resultados.

## install / instalar

```bash
pip install tarja-comprehend
```

**EN** · The only dependency is tarja. No boto3 needed: the package never opens a connection on its own.
**PT** · A única dependência é o tarja. Não precisa de boto3: o pacote nunca abre conexão sozinho.

## use / uso

```python
import boto3
from tarja_comprehend import ComprehendCompatClient, detect_pii_entities, redact

# offline, tarja only / offline, só tarja
detect_pii_entities(Text="reembolso no CPF 123.456.789-09", LanguageCode="pt")
# {'Entities': [{'Score': 0.95, 'Type': 'BR_CPF', 'BeginOffset': 17, 'EndOffset': 31}]}

# drop-in for the client you already have / no lugar do cliente q vc já tem
comprehend = ComprehendCompatClient(boto3.client("comprehend"))
comprehend.detect_pii_entities(Text="Mary's CPF is 123.456.789-09", LanguageCode="en")
# Comprehend finds NAME, tarja finds BR_CPF / o Comprehend acha NAME, o tarja acha BR_CPF

# detect + redact in one go / detecta e redige de uma vez
redact("reembolso no CPF 123.456.789-09")  # 'reembolso no CPF [BR_CPF]'
redact("CPF 123.456.789-09", mask_mode="MASK")  # 'CPF **************'
```

## how it behaves / como se comporta

| EN | PT |
|---|---|
| pt, or any lang other than en/es, never goes to Comprehend (it'd refuse anyway). | pt, ou qualquer idioma fora de en/es, nunca vai pro Comprehend (ele recusaria mesmo). |
| On overlap the longer span wins, and tarja wins ties. So an ADDRESS w/ a CEP inside stays whole. | Se dois trechos se sobrepõem, fica o mais longo (empate: tarja). Um ADDRESS com CEP dentro não é quebrado. |
| `redact()` unions overlapping spans, so nothing in between slips out. | O `redact()` une trechos sobrepostos, então nada no meio escapa. |
| A Comprehend error (or a reply we can't read) is raised. It never turns into "no PII". | Erro do Comprehend (ou resposta ilegível) sobe. Nunca vira "sem PII". |
| Responses carry type, score and offsets. Never the value, same as Comprehend. | A resposta traz tipo, score e offsets. Nunca o valor, igual ao Comprehend. |
| Types keep tarja's names (`BR_CPF`). We don't pretend a CPF is an `SSN`. | Os tipos mantêm o nome do tarja (`BR_CPF`). CPF não é `SSN` e a gente não finge que é. |

### suspects / suspeitos

**EN** · A number shaped like a CPF whose check digit fails is usually a real CPF w/ a typo. W/
`report_invalid=True` it comes back at Score 0, so any score threshold drops it. `redact()` always removes
suspects and never thresholds them. Bottom line: to remove PII, use `redact()`, not a threshold.

**PT** · Número com cara de CPF e dígito errado quase sempre é um CPF real digitado errado. Com
`report_invalid=True` ele volta c/ Score 0, e aí qualquer limiar joga fora. O `redact()` tira suspeito sempre,
sem limiar. Ou seja: p/ remover PII, `redact()`. Não confie em limiar.

## with Bedrock / com o Bedrock

**EN** · Bedrock Guardrails has no Brazil-specific PII type, and it doesn't look at tool results you send
back to the model. Run `redact()` on the prompt and on every tool result before calling `converse`. There's
a Lambda in `examples/lambda_handler.py`.

**PT** · O Guardrails do Bedrock não conhece PII brasileira e nem olha o resultado de ferramenta que volta
pro modelo. Passe o `redact()` no prompt e em cada resultado de ferramenta antes do `converse`. Exemplo pronto
em `examples/lambda_handler.py`.

## known limits / limites conhecidos

**EN**
- Tested against Comprehend's official API model (botocore's Stubber checks every request and response
  shape), plus a fake client. Not run against the live API yet.
- Comprehend's real-time APIs cap the input size. If you go over, Comprehend's error is raised as-is.
  Check the current quota and split long text yourself.
- Offsets count chars of the original Python string. How Comprehend counts emoji hasn't been checked against
  the real API.

**PT**
- Testado contra o modelo oficial da API do Comprehend (o Stubber do botocore confere cada chamada e o formato
  de cada resposta) e com um cliente falso. Ainda não rodou na API ao vivo.
- Tem limite de tamanho nas APIs em tempo real do Comprehend. Passou, o erro dele sobe como veio. Veja a cota
  atual e quebre texto longo antes.
- Os offsets contam caracteres da string Python original. Como o Comprehend conta emoji ainda não foi
  conferido na API real.

## dev

```bash
pip install -e ".[dev]"
pytest && ruff check . && ruff format --check . && mypy src
python tools/mutation_check.py   # plants bugs, all must be caught / planta bugs, todos têm q ser pegos
```

## licence / licença

Apache-2.0. Maria Alice Maia, https://github.com/macmaia. Not affiliated w/ AWS. / Sem vínculo c/ a AWS.
