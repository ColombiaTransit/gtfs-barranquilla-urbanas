#!/usr/bin/env python3
"""Bounded aggregate feasibility study: SIU progress and stop passage semantics."""
import argparse
import collections
import json
import math
import statistics
import time
from pathlib import Path
import probe_siu_realtime as base

PUNCTUALITY = {"DELAYED","SLIGHTLY_DELAYED","ON_TIME","SLIGHTLY_AHEAD_OF_TIME","AHEAD_OF_TIME","NOT_APPLICABLE"}
STATUS = base.KNOWN_STATUSES
def summarise(v, digits=1):
    if not v: return {"n":0}
    vs=sorted(v)
    return {"n":len(vs),"min":round(vs[0],digits),"median":round(statistics.median(vs),digits),
            "p90":round(vs[math.ceil(.9*len(vs))-1],digits),"max":round(vs[-1],digits)}
def number(v):
    if base.num(v): return float(v)
    if isinstance(v,str):
        try:
            n=float(v)
            if math.isfinite(n): return n
        except ValueError: pass
    return None
def distance(a,b):
    if not all(base.num(x.get(k)) for x in (a,b) for k in ("lat","lng")): return None
    lat1,lat2=map(math.radians,(a["lat"],b["lat"]))
    dlat=lat2-lat1;dlon=math.radians(b["lng"]-a["lng"])
    h=math.sin(dlat/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return 6371000*2*math.asin(math.sqrt(min(1,h)))
def passage(value):
    return value/1000 if base.num(value) and 946684800000 <= value <=4102444800000 else None
def inspect(itins,now):
    counts=collections.Counter(); ts=collections.Counter(); dist_ratio=[]; gaps=[]; td_after_last=[]
    segment_speeds=[]; time_error=[]; status_stats=collections.Counter()
    all_services=[]; all_stops=[]
    for it in itins:
        if str(it.get("n","")).strip()=="1234" or "PRUEBAS" in str(it.get("comps") or []).upper(): continue
        counts["regular_itineraries"]+=1
        static=base.objects(it.get("stops"))
        distances=[number(x.get("dis")) for x in static]
        counts["static_stop_records"]+=len(static)
        counts["numeric_dis"]+=sum(x is not None for x in distances)
        valid=bool(distances) and all(x is not None for x in distances)
        if valid:
            counts["routes_all_numeric_dis"]+=1
            if all(a<=b for a,b in zip(distances,distances[1:])):
                counts["routes_nondecreasing_dis"]+=1
            for i,(a,b) in enumerate(zip(static,static[1:])):
                d=distance(a,b)
                delta=distances[i+1]-distances[i]
                if d is not None and d>=20 and delta>0:
                    dist_ratio.append(delta/d)
        static_by_id={base.sid(x.get("id")):(i,distances[i]) for i,x in enumerate(static) if base.sid(x.get("id"))}
        for s in base.objects(it.get("servs")):
            counts["services"]+=1
            state=s.get("s")
            state=state if state in STATUS else "other"
            status_stats[state]+=1
            v=s.get("ts"); ts[v if isinstance(v,str) and v in PUNCTUALITY else "null" if v is None else "other"]+=1
            if state=="STARTED":
                counts["started"]+=1
            td=number(s.get("td"))
            key=(base.sid(it.get("id")),base.sid(s.get("id")))
            key=key if all(key) else None
            all_services.append((key,{"td":td,"s":state}))
            st=base.objects(s.get("stops"))
            visits=[]
            for x in st:
                stopid=base.sid(x.get("id")); pair=static_by_id.get(stopid)
                dts=passage(x.get("dts")); eta=passage(x.get("eta"))
                if pair:
                    all_stops.append(((key,stopid) if key and stopid else None,{"dts":dts,"eta":eta,"td":td,"dis":pair[1],"idx":pair[0]}))
                if dts is not None:
                    counts["dts_values"]+=1
                    if dts<=now: counts["dts_not_future"]+=1
                    if 0<=now-dts<=300: counts["dts_within_5min"]+=1
                    if eta is not None: time_error.append(dts-eta)
                    if pair and pair[1] is not None: visits.append((pair[0],pair[1],dts))
            visits.sort()
            if visits:
                counts["services_with_dts"]+=1
                if all(a[2]<=b[2] for a,b in zip(visits,visits[1:])): counts["services_dts_nondecreasing"]+=1
                if [x[0] for x in visits]==list(range(len(visits))): counts["services_dts_prefix_from_first_stop"]+=1
                for a,b in zip(visits,visits[1:]):
                    if b[0]==a[0]+1:
                        diff=b[2]-a[2]
                        if diff>=0: gaps.append(diff)
                        if diff>0 and b[1]>=a[1]: segment_speeds.append((b[1]-a[1])/diff*3.6)
            if state=="STARTED" and valid and td is not None:
                counts["started_with_numeric_td"]+=1
                if distances[0]<=td<=distances[-1]: counts["started_td_within_route_dis_range"]+=1
                if visits:
                    counts["started_with_td_and_dts"]+=1
                    last=visits[-1]
                    delta=td-last[1];td_after_last.append(delta)
                    if delta>=0: counts["td_at_or_after_last_dts_stop"]+=1
                    if last[0]+1<len(distances):
                        counts["td_dts_next_stop_comparisons"]+=1
                        if last[1]<=td<=distances[last[0]+1]: counts["td_between_last_dts_and_next_stop"]+=1
                        if last[1]-100<=td<=distances[last[0]+1]+100: counts["td_between_with_100_source_units_tolerance"]+=1
    si,sd=base.unique_index(all_services);sti,std=base.unique_index(all_stops)
    return {"counts":dict(counts),"source_statuses":dict(status_stats),"ts_punctuality":dict(ts),
            "dis_increment_divided_by_straight_line_m":summarise(dist_ratio,3),
            "td_minus_last_dts_stop_dis_started":summarise(td_after_last),
            "adjacent_dts_intervals_seconds":summarise(gaps),
            "adjacent_dts_speed_kmh_if_dis_meters":summarise(segment_speeds),
            "dts_minus_eta_seconds":summarise(time_error),
            "ambiguous_service_keys":sd,"ambiguous_stop_keys":std},si,sti
def compare(old,new,t0,t1):
    oserv,ostops=old;nserv,nstops=new
    counts=collections.Counter();td_delta=[];ages=[];speeds=[]; distances=[]
    for k in oserv.keys() & nserv.keys():
        a,b=oserv[k],nserv[k]
        if a["s"]==b["s"]=="STARTED" and a["td"] is not None and b["td"] is not None:
            counts["matched_started_with_td"]+=1
            delta=b["td"]-a["td"];td_delta.append(delta)
            if delta>0:counts["td_increased"]+=1
            elif delta<0:counts["td_decreased"]+=1
            else:counts["td_unchanged"]+=1
            if t1>t0:speeds.append(delta/(t1-t0)*3.6)
    for k in ostops.keys() & nstops.keys():
        a,b=ostops[k],nstops[k]
        if a["dts"] is None and b["dts"] is not None:
            counts["newly_populated_dts"]+=1
            ages.append(t1-b["dts"])
            if t0<=b["dts"]<=t1:counts["new_dts_within_observation_interval"]+=1
            elif b["dts"]<t0:counts["new_dts_before_previous_observation"]+=1
            else:counts["new_dts_future"]+=1
            if b["td"] is not None and b["dis"] is not None: distances.append(b["td"]-b["dis"])
        elif a["dts"] is not None and b["dts"] is not None:
            counts["previous_dts_still_populated"]+=1
            if a["dts"]!=b["dts"]:counts["existing_dts_value_changed"]+=1
        elif a["dts"] is not None and b["dts"] is None:counts["dts_disappeared"]+=1
    return {"counts":dict(counts),"td_delta_started":summarise(td_delta),
            "td_change_speed_kmh_if_meters":summarise(speeds),
            "new_dts_age_seconds":summarise(ages),"td_minus_dis_of_new_dts":summarise(distances)}
def run(samples,interval,output):
    result={"method":"Direct anonymous POST, aggregate progress/passages only","source":base.URL,
            "started_utc":base.now_utc(),"samples":[],"interval_seconds":interval}
    old=None; last=None
    for i in range(samples):
        meta,itins=base.request()
        meta["sample"]=i+1
        now=time.time()
        if itins is not None:
            report,si,sti=inspect(itins,now)
            meta.update(report)
            if old is not None: meta["comparison"]=compare(old,(si,sti),last,now)
            old=(si,sti);last=now
        result["samples"].append(meta)
        p=Path(output);p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(result,indent=2)+"\n")
        print(json.dumps({k:meta.get(k) for k in ("sample","result","http_status","counts","comparison")}),flush=True)
        if itins is None or i+1==samples:break
        time.sleep(interval)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--samples",type=int,choices=(1,2,3),default=2)
    p.add_argument("--interval",type=int,default=60)
    p.add_argument("--output",default="build/siu-progress/metrics.json")
    args=p.parse_args()
    if not 60<=args.interval<=300:p.error("interval must be 60..300")
    r=run(args.samples,args.interval,args.output)
    if any(s["result"]!="ok" for s in r["samples"]):raise SystemExit(1)
