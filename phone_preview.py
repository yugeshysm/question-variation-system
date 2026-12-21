"""Temporary Wi-Fi preview for the built VOID WALKER app."""
from pathlib import Path
from ipaddress import ip_network, ip_address
import asyncio
import secrets
import re
import sys
import time
import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

ip, prefix, port, token = sys.argv[1:]
network = ip_network(f"{ip}/{prefix}", strict=False)
origin = f"http://{ip}:{port}"
expires = time.monotonic() + 7200
dist = Path(__file__).resolve().parent / 'frontend/dist'
assets = {'/':dist/'index.html','/favicon.svg':dist/'favicon.svg'}
assets.update({'/assets/'+p.name:p for p in (dist/'assets').iterdir() if p.suffix in ('.js','.css')})
routes = {'GET':{'/api/v1/ready','/api/v1/health','/api/v1/progress','/api/v1/reviewer','/api/v1/history'},'POST':{'/generate','/api/v1/verify','/api/v1/cancel'}}
app = FastAPI(openapi_url=None,docs_url=None,redoc_url=None,redirect_slashes=False)

@app.api_route('/{resource:path}',methods=['GET','POST'])
async def preview(resource:str,request:Request):
    path = '/'+resource
    if (time.monotonic() >= expires or ip_address(request.client.host) not in network or
        request.headers.get('host') != f"{ip}:{port}"):
        return Response(status_code=403)
    headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'}
    if request.method=='GET' and path=='/test/'+token:
        response=RedirectResponse('/',303,headers=headers)
        response.set_cookie('vw_test',token,max_age=7200,httponly=True,samesite='lax')
        return response
    if not secrets.compare_digest(request.cookies.get('vw_test','').encode(),token.encode()):
        return Response(status_code=403)
    if request.method=='GET' and path in assets:
        return FileResponse(assets[path],headers=headers)
    pdf = request.method == 'GET' and re.fullmatch(r'/api/v1/history/[0-9]+/(questions|answers)\.pdf', path)
    if not pdf and path not in routes[request.method]:
        return Response(status_code=404)
    if request.method=='POST' and request.headers.get('origin')!=origin:
        return Response(status_code=403)
    body=bytearray()
    async for part in request.stream():
        if len(body)+len(part)>200000:
            return Response(status_code=413)
        body.extend(part)
    forward={k:v for k,v in request.headers.items() if k in ('content-type','x-job-id')}
    try:
        async with httpx.AsyncClient(timeout=2500,trust_env=False) as client:
            keys = {'/api/v1/history': ('q', 'page'), '/api/v1/verify': ('blind',)}.get(path, ())
            params = {k: request.query_params[k] for k in keys if k in request.query_params}
            result=await client.request(request.method,'http://127.0.0.1:8000'+path,params=params,headers=forward,content=bytes(body))
            if pdf and result.is_success:
                headers['Content-Disposition'] = result.headers.get('content-disposition', 'attachment')
            for key in ('X-Reviewer', 'X-Review-Mode'):
                if key in result.headers:
                    headers[key] = result.headers[key]
            return Response(result.content,status_code=result.status_code,media_type='application/pdf' if pdf and result.is_success else 'application/json',headers=headers)
    except httpx.HTTPError:
        return Response('{"detail":"Local API unavailable."}',503,media_type='application/json')

async def main():
    server=uvicorn.Server(uvicorn.Config(app,host=ip,port=int(port),access_log=False,
        proxy_headers=False,log_level='warning',timeout_graceful_shutdown=5))
    async def expire():
        await asyncio.sleep(7200)
        server.should_exit=True
    asyncio.create_task(expire())
    await server.serve()

if __name__=='__main__':
    asyncio.run(main())
