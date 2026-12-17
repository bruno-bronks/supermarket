# Exercício no Swagger
Em POST /v1/events use Try it out. Informe X-Demo-Key rio-edge nas etapas 1, 2 e 4 e rio-revisor na etapa 3. Envie uma linha por vez, sem os colchetes de uma lista.

```jsonl
{"id":"b1","session":"B","seq":1,"kind":"abrir"}
{"id":"b2","session":"B","seq":2,"kind":"observar","sku":"cafe","camera":"pegar","balanca":"devolver","confianca":0.98}
{"id":"b3","session":"B","seq":3,"kind":"revisar","decisao":"pegar"}
{"id":"b4","session":"B","seq":4,"kind":"sair"}
```
Após b2, GET /v1/sessions/B com rio-revisor mostra pending e zero centavos. O revisor simula conferência independente. Após b4, espere 2490 centavos e closed=true. GET /v1/insights com rio-gestor inclui essa sessão. Com sul-gestor a amostra continuará vazia em banco novo.

ID único por loja. Reenvio idêntico retorna o estado atual e duplicado=true. Conflito de sequência, estado ou ID retorna 409. Perfil inválido retorna 403, sessão invisível 404 e formato inválido 422. Não avance a sequência em erro. Consulte contracts/openapi.json e contracts/event.json. São gerados por python export.py. A validação condicional é feita no domínio.

Para execuções com vários clientes, fila de revisão, prateleiras e agregados em `/v1/runs`, consulte os contratos de [S3](twin/09-contrato-s3.md) e [S4](twin/10-contrato-s4.md). O perfil rio-repositor serve apenas às prateleiras.

O assistente do gestor fica em `POST /v1/assistant`, com auditoria em `GET /v1/assistant/log`, ambos com rio-gestor. Veja o contrato de [S6](twin/12-contrato-s6.md).

No modo `piloto`, a chave `X-Demo-Key` é recusada e o acesso é por login: `/v1/auth/*`, `/v1/access` e `/v1/approvals`. Veja o contrato de [S7](twin/14-contrato-s7.md) e [operação](operations.md).

Consulte [o piloto](piloto.md) para os dois endpoints shadow e suas restrições.
