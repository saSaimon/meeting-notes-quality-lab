import unittest,json
from pathlib import Path
DOC=json.loads((Path(__file__).resolve().parents[1]/"fixtures/corpus.json").read_text())["documents"][0]
from src.evaluator import evaluate_content,tool_response
class Tests(unittest.TestCase):
    def test_null_candidate(self):self.assertEqual(evaluate_content(DOC,None),{"schema":False})
    def test_empty_schema(self):self.assertEqual(evaluate_content(DOC,{}),{"schema":False})
    def test_invalid_id(self):self.assertEqual(evaluate_content(DOC,{"summary":[{"id":[]}],"actions":[]}),{"schema":False})
    def test_confirmed_tool(self):self.assertEqual(tool_response({"status":200,"body":{"code":"PROCESSED"}},True),{"code":"PROCESSED","requires_review":False})
    def test_false_success(self):self.assertEqual(tool_response({"status":200,"body":{"code":"PROCESSED"}},False),{"code":"UNKNOWN","requires_review":True})
    def test_missing_receipt(self):self.assertEqual(tool_response(None,False),{"code":"UNKNOWN","requires_review":True})
    def test_failed_tool(self):self.assertEqual(tool_response({"status":503,"body":{"code":"PROCESSING_ERROR"}},False),{"code":"NOT_PROCESSED","requires_review":True})
if __name__=="__main__":unittest.main()
