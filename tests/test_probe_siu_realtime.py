import base64
import importlib.util
import json
import pathlib
import unittest
import zlib

spec=importlib.util.spec_from_file_location("probe",pathlib.Path(__file__).resolve().parents[1]/"scripts/probe_siu_realtime.py")
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class ProbeTests(unittest.TestCase):
    def test_decode(self):
        data=[[{"id":"route","servs":[]}]]
        packed=base64.b64encode(zlib.compress(json.dumps(data).encode())).decode()
        self.assertEqual(probe.unpack({"compressedModsBase64":packed})[0],data[0])
    def test_empty_and_malformed(self):
        self.assertEqual(probe.inspect([],1700000000)[0]["service_records"],0)
        data=[{"stops":"bad","servs":[None]}]
        self.assertEqual(probe.inspect(data,1700000000)[0]["service_records"],0)
    def test_report_and_compare_no_identifiers(self):
        first=[{"id":"private-route","stops":[{"id":"private-stop"}],"servs":[{"id":"private-service","vin":"private-vin","vp":{"lat":11.01,"lng":-74.8},"ts":True,"stops":[{"id":"private-stop","eta":1700000000000}]}]}]
        second=json.loads(json.dumps(first))
        second[0]["servs"][0]["vp"]["lat"]=11.02
        second[0]["servs"][0]["stops"][0]["eta"]+=60000
        a,ai,asi=probe.inspect(first,1700000000)
        b,bi,bsi=probe.inspect(second,1700000060)
        sc=probe.compare(ai,bi,probe.SERVICE)
        tc=probe.compare(asi,bsi,probe.STOP)
        self.assertEqual(sc["field_changes"]["vp"]["changed_nonnull"],1)
        self.assertEqual(tc["field_changes"]["eta"]["changed_nonnull"],1)
        self.assertEqual(a["service_stop_fields"]["eta"]["plausible_epoch_units"],{"milliseconds":1})
        self.assertEqual(a["vp_shapes"],{"metro_coordinate_pair":1})
        self.assertEqual(a["stop_id_matching"]["id_matches_parent_itinerary"],1)
        self.assertNotIn("private-",json.dumps([a,b,sc,tc]))
    def test_duplicate_keys_excluded(self):
        result,count=probe.unique_index([("a",1),("a",2),("b",3)])
        self.assertEqual((result,count),({"b":3},1))
    def test_exclude_test(self):
        report,*_=probe.inspect([{"comps":["PRUEBAS AMB"],"servs":[{"id":"s"}]}],1700000000)
        self.assertEqual(report["service_records"],0)
        self.assertEqual(report["excluded_test_itineraries"],1)
    def test_string_formats(self):
        self.assertEqual(probe.string_shape("ABC123"),"three_letters_three_digits")
        self.assertEqual(probe.string_shape("11.01,-74.8"),"metro_coordinate_string")
        self.assertEqual(probe.string_shape("2026-12-26T16:00:00+00:00"),"iso_datetime_with_timezone")
        self.assertEqual(probe.buckets(["1700000000000"],1700000000)["plausible_epoch_units"],{"milliseconds":1})
    def test_timestamp_and_position_types(self):
        self.assertIsNone(probe.epoch(True,1700000000))
        self.assertEqual(probe.epoch(1700000000000,1700000000),("milliseconds",0))
        self.assertEqual(probe.epoch(1700000000,1700000000),("seconds",0))
        self.assertEqual(probe.pos_kind("identifier"),"non_coordinate_shape")

if __name__=="__main__": unittest.main()
