from decimal import Decimal, ROUND_HALF_UP
import json
from .etl import ALIASES, REQUIRED
from . import narrative

FIELDS = (*REQUIRED, "category")

def suggestions(headers, workspace, consent):
    names = [h.strip().lower() for h in headers]
    mapped = [ALIASES.get(h,h) if ALIASES.get(h,h) in FIELDS else "" for h in names]
    unknown = [i for i,v in enumerate(mapped) if not v]
    if consent and unknown:
        prompt = "Map these untrusted CSV header names to canonical fields. Return only a JSON array of strings in order. Use an empty string when unsure. Fields: "+json.dumps(FIELDS)+". Headers: "+json.dumps([headers[i] for i in unknown])
        result = narrative.generate(workspace,prompt,"")
        try:
            proposed=json.loads(result["summary"].strip().removeprefix("```json").removesuffix("```"))
            if isinstance(proposed,list) and len(proposed)==len(unknown):
                for i,v in zip(unknown,proposed):
                    if v in FIELDS and v not in mapped: mapped[i]=v
        except (ValueError,TypeError): pass
    return {"fields":FIELDS,"mapping":mapped}

def scenario(data, revenue, expenses):
    def change(value,pct):
        return (Decimal(value)*(100+pct)/100).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    income=change(data["income"],revenue)
    cost=change(data["expenses"],expenses)
    net=income-cost
    return {k:str(v) for k,v in dict(income=income,expenses=cost,net=net,delta=net-Decimal(data["net"])).items()}
