#!/usr/bin/env python3
"""Bounded anonymous SIU GraphQL research; never persist response rows or identifiers."""
import argparse
import base64
import collections
import datetime as dt
import json
import math
import re
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

URL = "https://siu.ambq.gov.co/api/pis-gateway/graphql/http"
ORG = "11faeccb-148a-49ce-920b-33ac5807c2af"
OP = "ServiceMngCompressedItineraryListing"
QUERY = """query ServiceMngCompressedItineraryListing($organizationId:String) {
  ServiceMngCompressedItineraryListing(organizationId:$organizationId)
}"""
MAX_BODY = 20_000_000
MAX_DECODED = 80_000_000
SERVICE = ("id", "vin", "vp", "s", "ts", "td", "itt", "newETA", "arrivedTimeStamp")
STOP = ("id", "eta", "realETA", "dts")
KNOWN_STATUSES = {"READY_TO_START", "STARTED", "WAITING_TO_ARRIVE_TO_STARTING_POINT"}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

def unpack(result):
    if not isinstance(result, dict):
        raise ValueError("unexpected_result")
    packed = base64.b64decode(result["compressedModsBase64"], validate=True)
    obj = zlib.decompressobj()
    raw = obj.decompress(packed, MAX_DECODED+1)
    if len(raw) > MAX_DECODED or obj.unconsumed_tail or not obj.eof or obj.unused_data:
        raise ValueError("invalid_or_large_compressed_payload")
    root = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(root, list) or not root or not isinstance(root[0], list):
        raise ValueError("unknown_root")
    if any(not isinstance(x, dict) for x in root[0]):
        raise ValueError("unknown_itinerary_type")
    return root[0], len(packed), len(raw)

def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def epoch(v, now):
    if not num(v):
        return None
    for unit, scale in (("milliseconds", 1000), ("seconds", 1)):
        sec = v / scale
        if 946684800 <= sec <= 4102444800:
            return unit, sec - now
    return None

def pos_kind(v):
    # Only detect coordinate-shaped values, never save their coordinates.
    if isinstance(v, dict):
        for a,b in (("lat","lng"),("lat","lon"),("latitude","longitude")):
            if a in v and b in v:
                return "metro_coordinate_pair" if metro(v[a],v[b]) else "other_coordinate_pair"
        return "object_without_known_coordinates"
    if isinstance(v,list) and len(v)==2 and all(num(x) for x in v):
        return "metro_coordinate_array" if metro(*v) or metro(*v[::-1]) else "other_two_number_array"
    return "non_coordinate_shape"

def metro(lat,lon):
    return num(lat) and num(lon) and 10.5<=lat<=11.3 and -75.3<=lon<=-74.4

def objects(v):
    return [x for x in v if isinstance(x,dict)] if isinstance(v,list) else []

def typename(v):
    return type(v).__name__

def string_shape(v):
    if not isinstance(v,str):
        return None
    if not v.strip():
        return "empty"
    if re.fullmatch(r"[a-zA-Z]{3}[- ]?[0-9]{3}",v):
        return "three_letters_three_digits"
    if re.fullmatch(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}",v):
        return "uuid_like"
    if re.fullmatch(r"[0-9]+",v):
        return "digits"
    if re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?[,; ]+[+-]?[0-9]+(?:\.[0-9]+)?",v):
        a,b=map(float,re.split(r"[,; ]+",v))
        if metro(a,b) or metro(b,a): return "metro_coordinate_string"
        return "two_number_string"
    if re.fullmatch(r"[0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?",v):
        return "clock_time"
    try:
        date=dt.datetime.fromisoformat(v)
        if "T" in v or " " in v:
            return "iso_datetime_with_timezone" if date.tzinfo else "iso_datetime_without_timezone"
    except ValueError:
        pass
    return "other_string"

def buckets(values, now):
    types=collections.Counter()
    epoch_units=collections.Counter()
    epoch_buckets=collections.Counter()
    non_epoch_numeric=collections.Counter()
    string_formats=collections.Counter()
    for v in values:
        types[typename(v)]+=1
        shape=string_shape(v)
        if shape: string_formats[shape]+=1
        numeric_v=int(v) if shape=="digits" and len(v) in (10,13) else v
        e=epoch(numeric_v,now)
        if shape=="iso_datetime_with_timezone":
            e=("iso_datetime",dt.datetime.fromisoformat(v).timestamp()-now)
        if e:
            unit, delta=e
            epoch_units[unit]+=1
            if delta < -86400: k="past_over_24h"
            elif delta < -3600: k="past_1h_to_24h"
            elif delta < -300: k="past_5m_to_1h"
            elif delta < 0: k="past_0_to_5m"
            elif delta <= 300: k="future_0_to_5m"
            elif delta <= 3600: k="future_5m_to_1h"
            elif delta <= 86400: k="future_1h_to_24h"
            else: k="future_over_24h"
            epoch_buckets[k]+=1
        elif num(v):
            k="zero" if v==0 else "negative" if v<0 else "0_to_60" if v<=60 else "60_to_3600" if v<=3600 else "3600_to_86400" if v<=86400 else "over_86400"
            non_epoch_numeric[k]+=1
    return {"types":dict(types),"string_formats":dict(string_formats),"plausible_epoch_units":dict(epoch_units),
            "relative_time_buckets":dict(epoch_buckets),"non_epoch_numeric_buckets":dict(non_epoch_numeric)}

def unique_index(rows):
    result={}; ambiguous=set()
    for k,v in rows:
        if k is None: continue
        if k in result:
            ambiguous.add(k)
        else:
            result[k]=v
    for k in ambiguous: result.pop(k,None)
    return result,len(ambiguous)

def sid(v):
    return str(v) if isinstance(v,(str,int)) and not isinstance(v,bool) and str(v) else None

def inspect(itins, now):
    services=[]; stops=[]; stop_index_rows=[]; service_index_rows=[]
    test_count=0; regular=0; stop_comparisons=collections.Counter()
    for item in itins:
        comps=item.get("comps") or []
        if str(item.get("n","")).strip()=="1234" or "PRUEBAS" in str(comps).upper():
            test_count+=1
            continue
        regular+=1
        route=sid(item.get("id"))
        static_ids={sid(x.get("id")) for x in objects(item.get("stops"))}
        for s in objects(item.get("servs")):
            services.append(s)
            service_id=sid(s.get("id"))
            key=(route,service_id) if route and service_id else None
            service_index_rows.append((key,s))
            for st in objects(s.get("stops")):
                stops.append(st)
                stop_id=sid(st.get("id"))
                if stop_id: stop_comparisons["with_id"]+=1
                if stop_id and stop_id in static_ids: stop_comparisons["id_matches_parent_itinerary"]+=1
                stop_index_rows.append(((key,stop_id) if key and stop_id else None,st))
    si,sd=unique_index(service_index_rows)
    sti,std=unique_index(stop_index_rows)
    vf=[sid(s.get("vin")) for s in services if sid(s.get("vin"))]
    def fields(rows,names):
        return {k:buckets([r.get(k) for r in rows],now) for k in names}
    statuses=collections.Counter(str(s.get("s")) if str(s.get("s")) in KNOWN_STATUSES else "missing" if s.get("s") is None else "other" for s in services)
    new_eta=[s.get("newETA") for s in services if isinstance(s.get("newETA"),dict)]
    num_real=[s for s in stops if num(s.get("realETA")) and num(s.get("eta"))]
    report={"itineraries":len(itins),"regular_itineraries":regular,"excluded_test_itineraries":test_count,
        "service_records":len(services),"distinct_nonempty_vin_values":len(set(vf)),
        "service_records_with_vin":len(vf),"unambiguous_service_keys":len(si),"ambiguous_service_keys":sd,
        "service_stop_records":len(stops),"ambiguous_service_stop_keys":std,
        "stop_id_matching":dict(stop_comparisons),"statuses":dict(statuses),
        "service_fields":fields(services,SERVICE),"service_stop_fields":fields(stops,STOP),
        "newETA_eta":buckets([x.get("eta") for x in new_eta],now),
        "vp_shapes":dict(collections.Counter(pos_kind(s.get("vp")) for s in services if s.get("vp") is not None)),
        "eta_realETA_numeric_pairs":len(num_real),
        "eta_realETA_equal_pairs":sum(s["eta"]==s["realETA"] for s in num_real)}
    return report,si,sti

def compare(old,new,fields):
    common=old.keys() & new.keys()
    return {"matched":len(common),"new":len(new.keys()-old.keys()),"missing":len(old.keys()-new.keys()),
        "field_changes":{f:{"both_nonnull":sum(old[k].get(f) is not None and new[k].get(f) is not None for k in common),
            "changed_nonnull":sum(old[k].get(f) is not None and new[k].get(f) is not None and old[k].get(f)!=new[k].get(f) for k in common),
            "changed_presence":sum((old[k].get(f) is None)!=(new[k].get(f) is None) for k in common)} for f in fields}}

def request():
    body=json.dumps({"operationName":OP,"query":QUERY,"variables":{"organizationId":ORG}}).encode()
    req=urllib.request.Request(URL,data=body,method="POST",headers={
        "Content-Type":"application/json","Accept":"application/json","User-Agent":"ColombiaTransit-SIU-research/1.0",
    })
    meta={"started_utc":now_utc()}
    t=time.monotonic()
    try:
        # No cookie jar or authentication; no redirects.
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=35) as res:
            meta["http_status"]=res.status
            meta["content_type"]=res.headers.get_content_type()
            raw=res.read(MAX_BODY+1)
        meta["response_bytes"]=len(raw)
        if len(raw)>MAX_BODY: raise ValueError("body_too_large")
        payload=json.loads(raw)
        if not isinstance(payload,dict): raise ValueError("unexpected_graphql_root")
        if payload.get("errors"):
            meta["result"]="graphql_errors"
            meta["graphql_error_count"]=len(payload["errors"]) if isinstance(payload["errors"],list) else 1
            # Error messages can contain arbitrary source data: keep only count.
            return meta,None
        records,packed,decoded=unpack((payload.get("data") or {}).get(OP))
        meta.update(result="ok",compressed_bytes=packed,decompressed_bytes=decoded)
        return meta,records
    except urllib.error.HTTPError as e:
        meta.update(http_status=e.code,result="http_error")
        return meta,None
    except (urllib.error.URLError,TimeoutError,OSError) as e:
        meta.update(result="network_error",error_type=type(e).__name__)
        return meta,None
    except (TypeError,ValueError,KeyError,zlib.error) as e:
        meta.update(result="decode_error",error_type=type(e).__name__)
        return meta,None
    finally:
        meta["elapsed_seconds"]=round(time.monotonic()-t,2)
        meta["finished_utc"]=now_utc()

def run(samples,interval,output):
    output=Path(output)
    result={"method":"Direct anonymous POST, no browser, no cookies, no credentials",
            "source":URL,"operation":OP,"organization_id":ORG,"sample_target":samples,
            "interval_seconds":interval,"started_utc":now_utc(),"samples":[]}
    previous=None
    for i in range(samples):
        meta,records=request()
        meta["sample"]=i+1
        if records is not None:
            report,si,sti=inspect(records,time.time())
            meta.update(report)
            if previous is not None:
                meta["changes_vs_previous_successful_sample"]={"services":compare(previous[0],si,SERVICE),
                    "service_stops":compare(previous[1],sti,STOP)}
            previous=si,sti
        result["samples"].append(meta)
        result["finished_utc"]=now_utc()
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
        print(json.dumps({k:meta[k] for k in ("sample","result","http_status","elapsed_seconds","service_records","service_stop_records") if k in meta}),flush=True)
        # No retries after errors or rate-limit; a response with zero services is still a valid observation.
        if records is None or i+1==samples: break
        time.sleep(interval)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--samples",type=int,default=3,choices=range(1,5))
    p.add_argument("--interval",type=int,default=60)
    p.add_argument("--output",default="build/siu-realtime-probe/metrics.json")
    args=p.parse_args()
    if not 60<=args.interval<=300:
        p.error("interval must be 60..300 seconds")
    result=run(args.samples,args.interval,args.output)
    if not all(s["result"]=="ok" for s in result["samples"]):
        raise SystemExit(1)
