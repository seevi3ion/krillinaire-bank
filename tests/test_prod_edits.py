import copy, gzip, hashlib, importlib.util, json, pathlib, tempfile, unittest
SCRIPT=pathlib.Path(__file__).resolve().parents[1]/'scripts/apply_prod_edits.py'
spec=importlib.util.spec_from_file_location('prod_edits',SCRIPT);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class ProdEditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
        self.rev=self.root/'revisions/bank-1';self.rev.mkdir(parents=True)
        self.dev=self.root/'source/dev/questions';self.dev.mkdir(parents=True)
        (self.root/'source/questions').mkdir(parents=True)
        (self.root/'source/schedule.json').write_text(json.dumps({'day':1,'daily':[f'q{i}' for i in range(1,8)],'firstEndless':[f'q{i}' for i in range(11,21)],'archives':{},'extraEndless':[]}))
        self.manifest={'schema':2,'version':11,'edition':'test','revision':1,'totalCount':10,'questions':[],'archiveQuestions':[],'datasets':{},'beta':{'day':1,'daily':[f'q{i}' for i in range(1,11)],'firstEndless':[f'q{i}' for i in range(11,21)],'archives':{}},'dailySchedule':{'archives':{'1':[f'q{i}' for i in range(1,11)]}},'approvedRelease':{'activeRevision':1,'approvedCount':20}}
        self.source=self.raw(1);self.source.update(flare='from krillion.io',doubleChecked=True,limitedScopeAtLimit=False,custom={'keep':True})
        (self.root/'source/questions/q1.json').write_bytes(mod.encode(self.source))
        writes={}
        for i in range(1,21):
            q,ds=mod.compile_question(self.source if i==1 else self.raw(i),None,self.rev,writes)
            self.manifest['datasets'][q['dataset']]=ds
            self.manifest['archiveQuestions' if i<=10 else 'questions'].append(q)
        for p,b in writes.items():p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        (self.rev/'manifest.json').write_bytes(mod.encode(self.manifest))
        (self.root/'latest.json').write_bytes(mod.encode({'revision':1,'manifest':'revisions/bank-1/manifest.json'}))
        (self.dev/'q21.json').write_bytes(mod.encode(self.raw(21)))
        (self.dev/'_index.json').write_text('[]')
    def raw(self,i):
        return {'id':f'q{i}','creationNumber':i,'historyKey':f'history-{i}','themeId':'science','themeNumber':i,'pack':'science','prompt':f'Name a test subject {i}.','answers':[{'text':f'Answer {n}','aliases':[f'Alias {n}'],'tier':mod.TIERS[n%6],'source':'https://example.org','score':100-n,'id':f'answer-{i}-{n}'} for n in range(24)]}
    def request(self,kind,qid='q1',**more):
        raw=mod.load_full(self.root,qid,self.manifest,self.rev)
        return {'schema':1,'baseRevision':1,'changes':[{'kind':kind,'id':qid,'baseSourceSha':mod.git_sha(self.root/f'source/questions/{qid}.json'),'question':raw,**more}]}
    def new_manifest(self,writes):return json.loads(writes[self.root/'revisions/bank-2/manifest.json'])
    def test_edit_preserves_flags_unknown_fields_and_unchanged_payload_bytes(self):
        req=self.request('edit');raw=req['changes'][0]['question'];raw['prompt']='Edited question';raw['pack']=raw['themeId']='food-brands';raw['answers'][0]['aliases'].append('New alias')
        writes,deletes,rev=mod.plan(self.root,req);new=self.new_manifest(writes);q=next(q for q in new['archiveQuestions'] if q['id']=='q1')
        self.assertEqual(q['prompt'],'Edited question');self.assertEqual(q['pack'],'food-brands');self.assertEqual(q['flare'],'from krillion.io');self.assertTrue(q['doubleChecked']);self.assertEqual(q['custom'],{'keep':True});self.assertEqual(q['historyKey'],'history-1');self.assertEqual(sum(q['tierCounts'].values()),24)
        saved=json.loads(writes[self.root/'source/questions/q1.json']);self.assertEqual(saved['answers'][0]['aliases'][-1],'New alias')
        other=self.manifest['questions'][0]['shard']['path'];self.assertEqual(writes[self.root/'revisions/bank-2'/other],(self.rev/other).read_bytes());self.assertEqual(deletes,set())
        for record in new['questions']+new['archiveQuestions']:
            ref=record['shard'];self.assertEqual(hashlib.sha256(writes[self.root/'revisions/bank-2'/ref['path']]).hexdigest(),ref['sha256'])
    def test_return_copies_full_data_replaces_every_live_schedule_reference(self):
        writes,deletes,_=mod.plan(self.root,self.request('return',replacementId='q21'));new=self.new_manifest(writes)
        returned=json.loads(writes[self.dev/'q1.json']);self.assertEqual(returned,self.source)
        self.assertIn(self.root/'source/questions/q1.json',deletes);self.assertIn(self.dev/'q21.json',deletes)
        self.assertNotIn('q1',[q['id'] for q in new['archiveQuestions']]);self.assertIn('q21',new['beta']['daily']);self.assertNotIn('q1',new['dailySchedule']['archives']['1'])
        schedule=json.loads(writes[self.root/'source/schedule.json']);self.assertEqual(len(schedule['daily']),7);self.assertIn('q21',schedule['daily'])
        index=json.loads(writes[self.dev/'_index.json']);self.assertTrue(index[0]['doubleChecked']);self.assertEqual(index[0]['flare'],'from krillion.io');self.assertEqual(index[0]['totalDistinct'],24)
    def test_legacy_data_is_fully_reconstructed_with_aliases_and_tiers(self):
        raw=mod.load_full(self.root,'q2',self.manifest,self.rev);self.assertEqual(len(raw['answers']),24);self.assertEqual(raw['answers'][0]['aliases'],['Alias 0']);self.assertIn('id',raw['answers'][0]);self.assertEqual({a['tier'] for a in raw['answers']},set(mod.TIERS))
    def test_reject_stale_revision(self):
        req=self.request('edit');req['baseRevision']=0
        with self.assertRaisesRegex(ValueError,'Prod changed'):mod.plan(self.root,req)
    def test_reject_changed_source(self):
        req=self.request('edit');req['changes'][0]['baseSourceSha']='stale'
        with self.assertRaisesRegex(ValueError,'Source changed'):mod.plan(self.root,req)
    def test_reject_identity_change(self):
        req=self.request('edit');req['changes'][0]['question']['creationNumber']=99
        with self.assertRaisesRegex(ValueError,'cannot change'):mod.plan(self.root,req)
    def test_return_requires_replacement_when_dive_would_be_incomplete(self):
        # Owner explicitly allowed returning/remaking Prod questions without a replacement (even from Today's Dive)
        writes,deletes,_=mod.plan(self.root,self.request('return'))
        new=self.new_manifest(writes)
        self.assertNotIn('q1', new['beta']['daily'])
        self.assertIn(self.dev/'q1.json', writes)
        writes2,_,_=mod.plan(self.root,self.request('remake'))
        new2=self.new_manifest(writes2)
        self.assertNotIn('q1', new2['beta']['daily'])
        self.assertIn(self.root/'staging/hourly-vetting/q1.json', writes2)
    def test_reject_too_few_answers_and_invalid_category(self):
        req=self.request('edit');req['changes'][0]['question']['answers']=[]
        with self.assertRaisesRegex(ValueError,'21 answers'):mod.plan(self.root,req)
        req=self.request('edit');req['changes'][0]['question']['pack']='daily'
        with self.assertRaisesRegex(ValueError,'valid category'):mod.plan(self.root,req)
    def test_reject_duplicate_answers(self):
        req=self.request('edit');raw=req['changes'][0]['question'];raw['answers'][1]['text']=raw['answers'][0]['text']
        with self.assertRaisesRegex(ValueError,'Duplicate answer'):mod.plan(self.root,req)
    def test_failure_writes_only_status_and_no_partial_question_changes(self):
        req=self.request('edit');req['changes'][0]['question']['answers']=[]
        path=self.root/'source/admin_requests/fail.json';path.parent.mkdir();path.write_bytes(mod.encode(req));before=(self.root/'source/questions/q1.json').read_bytes();mod.process(self.root,path)
        self.assertEqual((self.root/'source/questions/q1.json').read_bytes(),before);self.assertFalse((self.root/'revisions/bank-2').exists());self.assertEqual(mod.read(self.root/'status/prod_edits/fail.json')['state'],'failed')
    def test_published_request_is_idempotent(self):
        req=self.request('edit');path=self.root/'source/admin_requests/once.json';path.parent.mkdir();path.write_bytes(mod.encode(req));mod.process(self.root,path);mod.process(self.root,path)
        self.assertEqual(mod.read(self.root/'latest.json')['revision'],2);self.assertFalse((self.root/'revisions/bank-3').exists())
    def test_added_answers_get_unique_persistent_ids(self):
        req=self.request('edit');raw=req['changes'][0]['question'];raw['answers'].append({'text':'New answer','aliases':[],'tier':'plankton'});raw['answers'][0]['id']='q1-admin-0'
        writes,_,_=mod.plan(self.root,req);saved=json.loads(writes[self.root/'source/questions/q1.json']);ids=[a['id'] for a in saved['answers']];self.assertEqual(len(ids),len(set(ids)));self.assertTrue(saved['answers'][-1]['id'].startswith('q1-admin-'))
    def test_duplicate_answer_ids_are_rejected(self):
        req=self.request('edit');raw=req['changes'][0]['question'];raw['answers'][1]['id']=raw['answers'][0]['id']
        with self.assertRaisesRegex(ValueError,'Answer IDs'):mod.plan(self.root,req)
    def test_theme_number_collisions_are_resolved_without_changing_identities(self):
        req=self.request('edit');req['changes'][0]['question']['themeNumber']=2;writes,_,_=mod.plan(self.root,req);new=self.new_manifest(writes);keys=[(q['themeId'],q['themeNumber']) for q in new['questions']+new['archiveQuestions']];self.assertEqual(len(keys),len(set(keys)))

if __name__=='__main__':unittest.main()
