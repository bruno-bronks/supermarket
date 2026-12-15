import json
from pathlib import Path
from app import app, Event
for name,data in [('openapi',app.openapi()),('event',Event.model_json_schema())]:
    Path(f'contracts/{name}.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
