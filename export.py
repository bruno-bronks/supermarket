import json
from pathlib import Path
from app import app, Event
from simulator.bancada.campanha import Campanha
from simulator.bancada.modelos import Anotacao,Bruto,Observacao,Previsao,Referencia,Registro,Saida,Tabela,Vista
for name,data in [('openapi',app.openapi()),('event',Event.model_json_schema()),
                  *((f'bancada/{m.__name__.lower()}',m.model_json_schema()) for m in (Observacao,Anotacao,Previsao,Saida,Campanha,Referencia,Bruto,Registro,Vista,Tabela))]:
    Path(f'contracts/{name}.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
