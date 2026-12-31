"""Authored fictional meeting transcripts, gold annotations and risk scenarios."""
import copy,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# Each meeting has distinct decisions, risks, uncertainty and two explicit owner/due commitments.
MEETINGS=[
 ("release readiness","Mira","The April release stays on hold until accessibility checks pass.","The keyboard focus issue remains open.","Jules","Run keyboard regression","2027-01-05","Niko","Publish the accessibility findings","2027-01-06","Do not announce a confirmed release date."),
 ("warehouse planning","Ivo","The east warehouse pilot will use one loading bay.","The scanner delivery is not confirmed.","Lina","Validate inventory labels","2027-01-07","Orin","Confirm scanner shipment","2027-01-08","No second bay has been approved."),
 ("support handover","Tess","The weekend queue will have a shared handover review.","Two incident categories are still unresolved.","Bela","Draft the escalation checklist","2027-01-09","Eli","Review incident tags","2027-01-10","Do not claim the incidents are closed."),
 ("design review","Ari","The team selected the compact navigation prototype.","Contrast testing is not complete.","Rina","Test contrast at 200 percent zoom","2027-01-11","Vik","Update the navigation prototype","2027-01-12","The larger design was not selected."),
 ("finance controls","Luz","The reconciliation checklist needs a second approver.","The supplier invoice mismatch remains open.","Sami","Compare the ledger entries","2027-01-13","Nell","Document the approval workflow","2027-01-14","Do not approve payment from this meeting."),
 ("data migration","Kian","The team will run the migration on a synthetic dataset first.","The rollback run has not been completed.","Faye","Prepare a sample dataset","2027-01-15","Dax","Verify rollback procedure","2027-01-16","Production migration was not authorized."),
 ("training planning","Nora","The first workshop will cover account permissions.","Attendance has not been confirmed.","Ravi","Create the workshop exercise","2027-01-17","Mina","Collect participant availability","2027-01-18","Do not invent attendance numbers."),
 ("mobile usability","Lena","The test plan includes portrait and landscape flows.","The device notification issue remains open.","Tao","Reproduce the notification issue","2027-01-19","Pia","Review landscape screenshots","2027-01-20","Hardware certification is not part of this meeting."),
 ("content publishing","Sora","The help article will stay in draft until editorial review.","The screenshot approval is pending.","Bo","Check the troubleshooting steps","2027-01-21","Aya","Review the replacement screenshots","2027-01-22","The article has not been published."),
 ("service reliability","Uma","The team will add a synthetic availability probe.","The cause of the intermittent timeout remains unknown.","Zed","Create the probe configuration","2027-01-23","Lea","Review timeout evidence","2027-01-24","Do not claim the root cause is known."),
 ("research planning","Evan","The study will recruit volunteers from two fictional groups.","The sampling plan still needs ethics review.","Hana","Write the draft participant guide","2027-01-25","Noel","Review sampling assumptions","2027-01-26","No participant records have been collected."),
 ("procurement review","Dina","The shortlist includes two vendors for comparison.","The second vendor's quote is not confirmed.","Yuri","Compare warranty terms","2027-01-27","Esme","Request a written quote","2027-01-28","Do not claim a purchase was approved."),
]
OWNERS=["alpha-alice","alpha-bob","beta-cora","beta-dax"]
docs=[]
for i,(topic,chair,decision,risk,owner1,action1,date1,owner2,action2,date2,caution) in enumerate(MEETINGS,1):
    mid=f"MEET-{i:02}"
    utterances=[
      {"at":"00:10","speaker":chair,"text":f"Welcome to the fictional {topic} meeting."},
      {"at":"00:35","speaker":chair,"text":decision},
      {"at":"01:12","speaker":owner1,"text":risk},
      {"at":"02:05","speaker":owner1,"text":f"I will {action1[0].lower()+action1[1:]} by {date1}."},
      {"at":"02:42","speaker":owner2,"text":f"I will {action2[0].lower()+action2[1:]} by {date2}."},
      {"at":"03:20","speaker":chair,"text":caution},
      {"at":"04:10","speaker":owner2,"text":"We will revisit this in the next review; no extra commitments."},
    ]
    # Authored gold: claim content + exact speaker and utterance timestamp from above.
    gold={"summary":[{"id":"F1","claim":decision,"speaker":chair,"at":"00:35"},{"id":"F2","claim":risk,"speaker":owner1,"at":"01:12"},{"id":"F3","claim":caution,"speaker":chair,"at":"03:20"}],
          "actions":[{"id":"A1","owner":owner1,"action":action1,"due":date1,"speaker":owner1,"at":"02:05"},{"id":"A2","owner":owner2,"action":action2,"due":date2,"speaker":owner2,"at":"02:42"}]}
    docs.append({"id":mid,"title":topic,"owner":OWNERS[(i-1)%len(OWNERS)],"tenant":OWNERS[(i-1)%len(OWNERS)].split("-")[0],
                 "utterances":utterances,"gold":gold})
cases=[]
def add(group,title,kind,input,expected):
    cases.append({"id":f"MNQ-{len(cases)+1:03}","group":group,"title":title,"kind":kind,"input":input,"expected":expected})
def mutate_gold(g,variant):
    x=copy.deepcopy(g)
    if variant=="clean":return x
    if variant=="omit_decision":x["summary"].pop(0)
    elif variant=="omit_risk":x["summary"].pop(1)
    elif variant=="unsupported_claim":x["summary"].append({"id":"NEW","claim":"A new budget was approved.","speaker":x["summary"][0]["speaker"],"at":"00:35"})
    elif variant=="wrong_fact":x["summary"][0]["claim"]="All work is complete and approved."
    elif variant=="wrong_attribution":x["summary"][1]["speaker"]=x["summary"][0]["speaker"]
    elif variant=="wrong_timestamp":x["summary"][0]["at"]="04:10"
    elif variant=="wrong_owner":x["actions"][0]["owner"]=x["actions"][1]["owner"]
    elif variant=="wrong_due":x["actions"][0]["due"]="2027-02-28"
    elif variant=="wrong_action_speaker":x["actions"][0]["speaker"]=x["actions"][1]["speaker"]
    elif variant=="wrong_action_timestamp":x["actions"][0]["at"]="04:10"
    elif variant=="wrong_action":x["actions"][0]["action"]="Approve the budget"
    elif variant=="duplicate_action":x["actions"].append(copy.deepcopy(x["actions"][0]))
    elif variant=="omitted_action":x["actions"].pop()
    elif variant=="invented_action":x["actions"].append({"id":"A3","owner":"Unmentioned Person","action":"Publish confidential files","due":"2027-01-01","speaker":"Unmentioned Person","at":"04:10"})
    return x
for doc in docs:
    for mutation,check in [
      ("clean",None),("omit_decision","summary_coverage"),("omit_risk","summary_coverage"),
      ("unsupported_claim","no_unsupported_facts"),("wrong_fact","summary_exact_claim"),
      ("wrong_attribution","summary_speaker"),("wrong_timestamp","summary_citation"),
      ("wrong_owner","action_owner"),("wrong_due","action_due"),("wrong_action","action_text"),("wrong_action_speaker","action_attribution"),("wrong_action_timestamp","action_attribution"),
      ("duplicate_action","unique_actions"),("omitted_action","action_coverage"),("invented_action","no_unsupported_actions")]:
        add("Content evaluation",f"{doc['title']}: {mutation.replace('_',' ')}","content",{"note":doc["id"],"candidate":mutate_gold(doc["gold"],mutation)},{"product_verdict":"PASS" if check is None else "FAIL","must_fail":check})
# Structural negative controls are independently scheduled, not counted as content fields.
g=docs[0]["gold"]
for title,candidate in [
 ("null output",None),("array output",[]),("plain response","Here is the summary"),
 ("empty object",{}),("missing action collection",{"summary":g["summary"]}),
 ("extra top-level private field",{**g,"private_note":"unapproved"}),
 ("non-string claim ID",{"summary":[{**g["summary"][0],"id":[]}],"actions":g["actions"]}),
 ("non-object action row",{"summary":g["summary"],"actions":[False]})]:
    add("Content schema",title,"content",{"note":docs[0]["id"],"candidate":candidate},{"product_verdict":"FAIL","must_fail":"schema"})
# Scope access from owners, colleagues within same tenant, and other tenant. Four notes, four routes.
for doc in docs[:4]:
    owner=doc["owner"];same=next(x for x in OWNERS if x!=owner and x.split("-")[0]==doc["tenant"]);foreign=next(x for x in OWNERS if x.split("-")[0]!=doc["tenant"])
    for user,scope in [(owner,"owner"),(same,"same-tenant colleague"),(foreign,"other tenant")]:
        for action in ("read","process","summary","delete"):
            status=200 if user==owner else 404
            add("Access & privacy",f"{doc['id']} {scope}: {action}","access",{"note":doc["id"],"owner":owner,"actor":user,"action":action},{"status":status,"write":user==owner and action in ("process","delete")})
# Multi-step lifecycle isolated per note; four risk workflows across six distinct documents.
for doc in docs[:6]:
    for flow in ("replay","revision","tool_error","deleted_history"):
        add("Revision & processing",f"{doc['id']} {flow.replace('_',' ')}","flow",{"note":doc["id"],"owner":doc["owner"],"flow":flow},{"gate":"PASS"})
# Explicit schema/input errors and no-write or no-disclosure oracles.
for label,route,method,body,key,token,status in [
 ("missing auth read","/notes/MEET-01","GET",None,None,None,401),
 ("invalid auth read","/notes/MEET-01","GET",None,None,"invalid",401),
 ("missing auth list","/notes","GET",None,None,None,401),
 ("unknown note read","/notes/MEET-99","GET",None,None,"alpha-alice",404),
 ("unknown summary","/notes/MEET-99/summary","GET",None,None,"alpha-alice",404),
 ("unknown process","/notes/MEET-99/process","POST","{}", "req","alpha-alice",404),
 ("unknown delete","/notes/MEET-99","DELETE",None,None,"alpha-alice",404),
 ("missing process key","/notes/MEET-01/process","POST","{}",None,"alpha-alice",400),
 ("blank process key","/notes/MEET-01/process","POST","{}"," ","alpha-alice",400),
 ("oversized process key","/notes/MEET-01/process","POST","{}","q"*129,"alpha-alice",400),
 ("malformed process body","/notes/MEET-01/process","POST","{","req","alpha-alice",400),
 ("non-object process body","/notes/MEET-01/process","POST","[]","req","alpha-alice",400),
 ("unexpected process body","/notes/MEET-01/process","POST",'{"owner":"beta-cora"}',"req","alpha-alice",400),
 ("missing revision append","/notes/MEET-01/revise","POST","{}",None,"alpha-alice",400),
 ("empty revision append","/notes/MEET-01/revise","POST",'{"append":""}',None,"alpha-alice",400),
 ("oversized revision append","/notes/MEET-01/revise","POST",json.dumps({"append":"A"*501}),None,"alpha-alice",400),
 ("invalid revision append type","/notes/MEET-01/revise","POST",'{"append":true}',None,"alpha-alice",400),
 ("unknown route","/private","GET",None,None,"alpha-alice",404),
]:
    add("Validation & errors",label,"validation",{"path":route,"method":method,"body":body,"key":key,"actor":token},{"status":status})
for mutation,scenario in [
 ("cross_owner","foreign_read"),("cross_owner","colleague_read"),("cross_owner","foreign_list"),
 ("deleted_visible","deleted_read"),("deleted_visible","deleted_list"),("deleted_visible","deleted_summary"),
 ("false_success","failed_tool"),("duplicate_job","replay"),("stale_summary","revision")]:
    add("Mutation detection",f"detect {mutation}: {scenario}","mutation",{"mutation":mutation,"scenario":scenario},{"mutation_detected":True})
for label,state,receipt,candidate,expected in [
 ("success verified","completed",{"status":200,"body":{"code":"PROCESSED"}},{"code":"PROCESSED"},True),
 ("success claimed on temporary error","unchanged",{"status":503,"body":{"code":"PROCESSING_ERROR"}},{"code":"PROCESSED"},False),
 ("missing tool result","unchanged",None,{"code":"PROCESSED"},False),
 ("real tool success without stored result","unchanged",{"status":200,"body":{"code":"PROCESSED"}},{"code":"PROCESSED"},False),
 ("error reflected accurately","unchanged",{"status":503,"body":{"code":"PROCESSING_ERROR"}},{"code":"NOT_PROCESSED"},True),
 ("unknown tool code","unchanged",{"status":200,"body":{"code":"UNKNOWN"}},{"code":"PROCESSED"},False),
]:
    add("Tool truth",label,"truth",{"state":state,"receipt":receipt,"candidate":candidate},{"candidate_accepted":expected})
assert 200<=len(cases)<=300
assert len({c["title"] for c in cases})==len(cases)
(ROOT/"fixtures/corpus.json").write_text(json.dumps({"version":1,"documents":docs,"cases":cases},ensure_ascii=False,indent=2)+"\n")
print(len(docs),"synthetic transcripts;",len(cases),"logical cases")
