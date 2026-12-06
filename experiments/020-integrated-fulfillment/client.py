import requests

def read_stock(base,tenant,headers=None):
    return requests.get(base.rstrip("/")+"/stock",headers={**(headers or {}),"X-Tenant":str(tenant)},timeout=4)

def action(base,tenant,id,qty,command,headers=None):
    return requests.post(base.rstrip("/")+"/"+command,
        headers={**(headers or {}),"X-Tenant":str(tenant)},
        json={"id":id,"quantity":qty},timeout=4)
