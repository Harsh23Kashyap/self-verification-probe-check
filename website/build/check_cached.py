from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[2]
p=root/'website/public/data.json'
assert hashlib.sha256(p.read_bytes()).hexdigest() == "db96c405298e3aad8b657a9113cff5fbdf50ee4d5213c27675cf36faf0d49ccf"
data=json.loads(p.read_text())
body={k:v for k,v in data.items() if k!='data_sha256'}
assert hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()==data['data_sha256']
claims={c['id']:c for c in json.loads((root/'claims.json').read_text())['claims']}
for c in data['claims']:
 assert c['text']==claims[c['id']]['text'] and c['display_values']==claims[c['id']]['display_values']
assert len(data['traces'])==484
print('Saved projection integrity and claims PASS',len(data['traces']),len(data['claims']))
