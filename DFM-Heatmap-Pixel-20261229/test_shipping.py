"""Mutation tests. Each counterexample must fail on its meaning before the fingerprint."""
import unittest
from pathlib import Path
if Path(__file__).with_name("dfm_shipping.py").is_file():
    import dfm_shipping as model
else:
    import s5_ship_replay as model

class ShippingStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables=model.read()

    def mutate(self,table,fn,match,changes):
        rows=self.tables[table].copy()
        index=next(i for i,r in enumerate(rows) if all(r[k]==v for k,v in match.items()))
        row=rows[index]
        self.assertTrue(changes.keys()<=row.keys() and any(row[k]!=v for k,v in changes.items()))
        rows[index]=dict(row,**changes)
        with self.assertRaisesRegex(ValueError,"Evidence mismatch"):
            fn(dict(self.tables,**{table:rows}))

    def test_full(self):
        report=model.verify(self.tables)
        self.assertEqual(report["sha256"],"4072e54202cc2dcfe93188e3403e429a223ac87136c230b0016103430366fe4f")
        self.assertEqual([report[k]for k in ("rows","ordinary_5","pix_cursor_steps","detail_steps")],[5422,640,160,560])

    def test_build_enum(self):
        self.mutate("enum",model.stamp,{"code":"4"},{"label":"Test"})

    def test_build_logger(self):
        self.mutate("benchmark",model.stamp,{"verbosity":"4","index":"0"},{"arg":"0"})

    def test_build_export(self):
        self.mutate("lua",model.switches,{"key":"UE_BUILD_SHIPPING","hd":"1"},{"value":"0"})

    def test_warning_is_conditional(self):
        self.mutate("thread",model.switches,{"multi":"1","verbosity":"3"},{"warnings":"1"})

    def test_allowed_names_do_not_advance(self):
        self.mutate("thread",model.switches,{"names":"6","collect":"1","namedArg":"1"},{"state":"4"})

    def test_macro_is_not_automatic(self):
        self.mutate("gr",model.source,{"build":"SHIPPING","forceStats":"1","namedEvents":"0"},{"gpuStats":"1"})

    def test_auxiliary_literal(self):
        self.mutate("literals",model.source,{"name":"STATGROUP_physics"},{"utf16":"1"})

    def test_equality_is_not_a_move(self):
        self.mutate("pose",model.positions,{"test":"equal","start":"9","request":"97","reply":"97"},{"final":"1"})

    def test_rotation_is_not_translation(self):
        self.mutate("pose",model.positions,{"test":"same","rotated":"1","final":"4"},{"final":"1"})

    def test_move_requires_receipt(self):
        self.mutate("pose",model.positions,{"test":"far","request":"0","start":"9"},{"final":"1"})

    def test_timer_uses_different_callback(self):
        self.mutate("round",model.rounds,{"type":"4","registered":"0x930c050"},{"registered":"0x930bda0"})

    def test_type_two_enters_five(self):
        self.mutate("round",model.rounds,{"type":"2","before":"8","after":"5"},{"after":"9"})

    def test_type_four_no_main_view(self):
        self.mutate("round",model.rounds,{"type":"4","cursor":"3"},{"views":"3"})

    def test_issue_source(self):
        self.mutate("issue",model.output,{"path":"setup","fixture":"valid"},{"command":model.COMMANDS[0]})

    def test_absent_group_is_accepted(self):
        self.mutate("receive",model.output,{"fixture":"active","command":"stat TEST_Missing_937"},{"action":"-"})

    def test_external_access(self):
        self.mutate("matrix",model.matrix,{"path":"5","names":"batch","seeded":"1"},{"externalHits":"1"})

    def test_wrong_cursor(self):
        self.mutate("matrix",model.matrix,{"path":"5","initial":"0","matched":"1","pose":"same"},{"state":"4","cursor":"2"})

    def test_overflow(self):
        self.mutate("matrix",model.matrix,{"path":"5","initial":"-2147483648"},{"counter":"-2147483649"})

    def test_nine_still_waits_at_one(self):
        self.mutate("matrix",model.matrix,{"path":"9","initial":"1","matched":"1"},{"cursor":"2"})

    def test_missing_ack(self):
        self.mutate("matrix",model.matrix,{"path":"9","initial":"-2","matched":"0"},{"cursor":"2"})

    def test_twelve_already_advances_at_one(self):
        self.mutate("matrix",model.matrix,{"path":"12","initial":"1","pose":"finishedMore"},{"dumpIndex":"0"})

    def test_remaining_pose_is_not_finished(self):
        self.mutate("matrix",model.matrix,{"path":"12","initial":"0","pose":"more"},{"state":"11"})

    def test_command_does_not_fill_empty_map(self):
        self.mutate("print",model.endings,{"batch":"1","fixture":"noEntry","ticks":"66"},{"formatted":"0.0"})

    def test_stop_does_not_print(self):
        self.mutate("end",model.endings,{"start":"5","seeded":"9.5"},{"formatted":"9.5"})

    def test_sibling_zero(self):
        self.mutate("otherreads",model.secondary,{"key":"SlateUI"},{"observed":"-19.0"})

    def test_positive_control(self):
        self.mutate("otherreduce",model.secondary,{"input":"ladder"},{"mean":"0.0"})

    def test_flag_not_counter(self):
        self.mutate("branches",model.structural,{"pc":"0x92dbbbc"},{"instruction":"cbz w9,0x92dbbc0"})

    def test_actual_store_site(self):
        self.mutate("anchors",model.structural,{"site":"0x92e7118"},{"label":"str w8,[x19,72]"})

if __name__=="__main__":
    unittest.main()
