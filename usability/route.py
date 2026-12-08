from fastapi import APIRouter, HTTPException, Request
from usability.statistics import observations, summarize

router=APIRouter(tags=['ПЧМИ: статистика интерфейса'])
@router.post('/analyze')
async def analyze(request: Request):
    raw=await request.body()
    if len(raw)>2_000_000: raise HTTPException(413,'Журнал слишком большой')
    import json
    try:
        events=json.loads(raw)
        if not isinstance(events,list) or any(not isinstance(x,dict) for x in events): raise ValueError()
        rows=observations(events,'lab3')
        return {'observations':rows,'statistics':summarize(rows,'lab3')}
    except (ValueError,TypeError,AttributeError,KeyError):
        raise HTTPException(422,'Некорректный формат журнала')
