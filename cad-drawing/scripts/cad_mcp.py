"""Local stdio adapter. The host reviews drawings independently of these tools."""
import os
from pathlib import Path
import re
from typing import Any

from mcp.server.fastmcp import FastMCP
from assistant import LIBRARY, digest, plan, read, require, run

server=FastMCP("cad-assistant")
ROOT=Path(os.environ.get('CAD_WORKSPACE','runs')).resolve()


def task(job):
    require(re.fullmatch(r'[A-Za-z0-9_-]{1,48}',job),'任务名仅支持字母、数字、下划线和连字符')
    path=ROOT/job
    require(not path.is_symlink() and path.resolve().parent==ROOT,'任务目录不安全')
    return path


@server.tool()
def cad_catalog() -> dict[str, Any]:
    """返回本地中文语法、字段别名和示例配方。新结构可直接使用 recipe。"""
    catalog=read(LIBRARY)
    return dict(families={k:dict(names=v['names'],fields=v['fields']) for k,v in catalog.items()},
                example=read(LIBRARY.parent.parent/'examples/recipes/guide-fork.json'))


@server.tool()
def cad_plan(request: str='', recipe: dict|None=None, changes: dict|None=None) -> dict[str, Any]:
    """预检中文请求或数据配方。需要补充的参数和未解释条款必须处理。"""
    return plan(request,recipe,changes)


@server.tool()
def cad_draw(job: str, request: str='', recipe: dict|None=None, changes: dict|None=None) -> dict[str, Any]:
    """新建任务，按参数生成 STEP、图纸、证据和专用 Skill。仍须读图复核。"""
    result=plan(request,recipe,changes)
    if result['state']!='READY':
        return result
    return run(result['recipe'],task(job),dict(request=request,changed=changes or {},
               evidence=result.get('evidence'),interface='mcp'))


@server.tool()
def cad_inspect(job: str) -> dict[str, Any]:
    """核对本工具任务的文件清单并返回实测结果。只读，不能签发。"""
    path=task(job)
    gate=path/'gate.json'
    require(gate.is_file() and not gate.is_symlink(),'找不到门禁记录')
    data=read(gate)
    if data['state']=='BLOCKED':
        return dict(state='BLOCKED',reason=data['reason'])
    require(data['state'] in ('PASS','REVIEW'),'未知状态')
    issued=data['state']=='PASS'
    folder=path/('delivery' if issued else 'pending')
    require(not folder.is_symlink() and folder.is_dir(),'任务目录无效')
    files=list(folder.iterdir())
    require(all(f.is_file() and not f.is_symlink() for f in files),'任务包含无效文件')
    if issued:
        manifest=folder/'manifest.json'
        require(digest(manifest)==data['manifest_sha256'],'清单已变化')
        files.remove(manifest)
        expected=read(manifest)['sha256']
    else:
        expected=data['files']
    require(expected=={f.name:digest(f) for f in files},'任务内容已变化')
    return dict(state=data['state'],parameters=read(folder/'recipe.json')['params'],
                checks=read(folder/'checks.json'),interference=read(folder/'interference.json'),
                trace=read(folder/'trace.json'),preview=str(folder/'sheet.png'))


@server.tool()
def cad_compare(left_job: str, right_job: str) -> dict[str, Any]:
    """比较已校验任务的参数变化及模型摘要，不据此推断几何等价。"""
    left,right=map(cad_inspect,(left_job,right_job))
    require('parameters' in left and 'parameters' in right,'存在被阻断的任务')
    a,b=left['parameters'],right['parameters']
    return dict(changes={k:[a.get(k),b.get(k)] for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)},
                step_sha256=[x['trace']['step'] for x in (left,right)])


if __name__=='__main__':
    server.run(transport='stdio')
