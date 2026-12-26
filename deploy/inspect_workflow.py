"""Usage: python inspect_workflow.py your-api-workflow.json
Lists exact node IDs/input names. Does not contact any service.
"""
import json,sys
j=json.load(open(sys.argv[1],encoding='utf-8'))
if 'nodes' in j:
    raise SystemExit('This is UI JSON. Export API format instead.')
for key,node in j.items():
    print(key, node.get('class_type'), node.get('_meta',{}).get('title',''))
    for name,value in node.get('inputs',{}).items():
        if not isinstance(value,list):
            print('   '+key+':'+name+' = '+str(value)[:100])
