import sys
import pathlib
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import probe_siu_progress as p
import audit_siu_gtfs_crosswalk as x

class ProgressTests(unittest.TestCase):
    def make(self,td,dts2=None):
        return [{"id":"route","stops":[{"id":"a","dis":0,"lat":11.0,"lng":-74.8},{"id":"b","dis":110,"lat":11.001,"lng":-74.8},{"id":"c","dis":220,"lat":11.002,"lng":-74.8}],"servs":[{"id":"private-service","s":"STARTED","ts":"ON_TIME","td":td,"stops":[{"id":"a","dts":1700000000000,"eta":1700000000000},{"id":"b","dts":dts2},{"id":"c"}]}]}]
    def test_distance_and_passages(self):
        a,ai,as_=p.inspect(self.make(50),1700000000)
        b,bi,bs=p.inspect(self.make(150,1700000040000),1700000060)
        c=p.compare((ai,as_),(bi,bs),1700000000,1700000060)
        self.assertEqual(a["counts"]["td_between_last_dts_and_next_stop"],1)
        self.assertEqual(b["counts"]["services_dts_nondecreasing"],1)
        self.assertEqual(a["ts_punctuality"],{"ON_TIME":1})
        self.assertEqual(c["counts"]["new_dts_within_observation_interval"],1)
        self.assertEqual(c["counts"]["td_increased"],1)
        self.assertNotIn("private-service",str([a,b,c]))
    def test_missing_distance(self):
        it=self.make(50);it[0]["stops"][1]["dis"]=None
        a,*_=p.inspect(it,1700000000)
        self.assertNotIn("routes_all_numeric_dis",a["counts"])
    def test_crosswalk_does_not_double_count(self):
        seq=[{"siu_itinerary_uuid":"r","siu_stop_uuid":"s1","siu_display_name":"R","likely_test_itinerary":"false"},
             {"siu_itinerary_uuid":"r","siu_stop_uuid":"s2","siu_display_name":"R","likely_test_itinerary":"false"},
             {"siu_itinerary_uuid":"test","siu_stop_uuid":"s1","siu_display_name":"T","likely_test_itinerary":"true"}]
        aliases=[{"siu_itinerary_uuid":"r","siu_stop_uuid":"s1","candidate_stop_id":"alias"},
                 {"siu_itinerary_uuid":"r","siu_stop_uuid":"s2","candidate_stop_id":"alias"}]
        pats=[{"pattern_id":"p","route_id":"R","stop_id":v} for v in ("SIU_s1","alias")]
        stops=[{"stop_id":v} for v in ("SIU_s1","alias")]
        result=x.audit(seq,aliases,pats,stops,[])
        self.assertEqual(result["regular_itineraries"],1)
        self.assertEqual(result["source_stop_occurrences"],2)
        self.assertEqual(result["direct_stop_id_present"],1)
        self.assertEqual(result["candidate_alias_only_present"],1)
        self.assertEqual(result["itineraries"][0]["top_pattern_candidates"][0]["total"],2)
if __name__=="__main__":unittest.main()
