#!/usr/bin/env python3
"""Offline SIU stop UUID/candidate-alias coverage diagnostic against current TPC inputs.
Never creates an authoritative mapping, nor uses live vehicle records.
"""
import argparse
import collections
import csv
import json
from pathlib import Path

def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))

def audit(sequences,aliases,patterns,stops,matches):
    alias=collections.defaultdict(set)
    for a in aliases:
        if a["candidate_stop_id"]:
            alias[a["siu_itinerary_uuid"],a["siu_stop_uuid"]].add(a["candidate_stop_id"])
    names={r["siu_name"]:r for r in matches}
    itineraries=collections.defaultdict(list)
    for row in sequences:
        if row["likely_test_itinerary"].lower()=="true": continue
        itineraries[row["siu_itinerary_uuid"]].append(row)
    stop_ids={r["stop_id"] for r in stops}
    pats=collections.defaultdict(set);routes={}
    for s in patterns:
        pats[s["pattern_id"]].add(s["stop_id"])
        routes[s["pattern_id"]]=s["route_id"]
    result=[]
    for uuid,rows in itineraries.items():
        name=rows[0]["siu_display_name"]; n=len(rows)
        choice=[]
        direct=alias_only=direct_any_pattern=alias_any_pattern=0
        all_pattern_stop_ids=set().union(*pats.values()) if pats else set()
        for row in rows:
            own="SIU_"+row["siu_stop_uuid"]
            candidates=alias[uuid,row["siu_stop_uuid"]]
            direct+=own in stop_ids
            alias_only+=own not in stop_ids and bool(candidates & stop_ids)
            direct_any_pattern+=own in all_pattern_stop_ids
            alias_any_pattern+=own not in all_pattern_stop_ids and bool(candidates & all_pattern_stop_ids)
            choice.append((own,candidates))
        scores=[]
        for p,ids in pats.items():
            direct_count=sum(own in ids for own,_ in choice)
            alias_count=sum(own not in ids and bool(a & ids) for own,a in choice)
            if direct_count+alias_count:
                scores.append({"pattern_id":p,"route_id":routes[p],"direct":direct_count,"candidate_alias_only":alias_count,"total":direct_count+alias_count})
        scores.sort(key=lambda x:(-x["total"],x["pattern_id"]))
        result.append({"siu_itinerary_uuid":uuid,"siu_name":name,"source_occurrences":n,
            "direct_stop_id_present":direct,"candidate_alias_only_present":alias_only,
            "direct_used_in_any_pattern":direct_any_pattern,"alias_only_used_in_any_pattern":alias_any_pattern,
            "historical_amb_candidate":names.get(name,{}).get("amb_base_candidate",""),
            "historical_decision":names.get(name,{}).get("decision_status",""),
            "top_pattern_candidates":scores[:3]})
    result.sort(key=lambda r:r["siu_name"])
    return {"method":"Static ID membership only; historical aliases are unconfirmed, no order/geometry/route authority",
        "regular_itineraries":len(result),"source_stop_occurrences":sum(r["source_occurrences"] for r in result),
        "direct_stop_id_present":sum(r["direct_stop_id_present"] for r in result),
        "candidate_alias_only_present":sum(r["candidate_alias_only_present"] for r in result),
        "direct_used_in_any_pattern":sum(r["direct_used_in_any_pattern"] for r in result),
        "alias_only_used_in_any_pattern":sum(r["alias_only_used_in_any_pattern"] for r in result),
        "itineraries_best_pattern_at_least_70pct":sum(bool(r["top_pattern_candidates"]) and r["top_pattern_candidates"][0]["total"]/r["source_occurrences"]>=.7 for r in result),
        "itineraries_best_pattern_at_least_90pct":sum(bool(r["top_pattern_candidates"]) and r["top_pattern_candidates"][0]["total"]/r["source_occurrences"]>=.9 for r in result),
        "itineraries":result}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",default=".")
    p.add_argument("--output",default="build/siu-crosswalk/diagnostic.json")
    args=p.parse_args();root=Path(args.root)
    r=audit(*[read(root/name) for name in (
        "research/siu/siu_route_stop_sequences.csv","research/siu/siu_stop_occurrence_crosswalk.csv",
        "data/patterns.csv","data/stops.csv","research/siu/route_matches.csv")])
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k!="itineraries"},indent=2))
