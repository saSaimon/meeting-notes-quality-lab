"""Fixed-loopback HTTP and independent read-only SQLite snapshot oracle."""
import http.client,json,time
def request(port,method,path,actor,body=None,key=None,fault=False):
    headers={"Content-Type":"application/json"}
    if actor is not None:headers["Authorization"]="Bearer "+actor
    if key is not None:headers["Idempotency-Key"]=key
    if fault:headers["X-Fictional-Fault"]="temporary"
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=4);start=time.perf_counter()
    try:
        conn.request(method,path,body=body if isinstance(body,str) else json.dumps(body) if body is not None else None,headers=headers)
        response=conn.getresponse()
        return {"status":response.status,"body":json.loads(response.read()),"content_type":response.getheader("Content-Type"),"elapsed_ms":round((time.perf_counter()-start)*1000,3),"path":path,"method":method}
    finally:conn.close()
def snapshot(store):
    with store.lock:
        notes={oid:{"owner":owner,"tenant":tenant,"revision":revision,"deleted":bool(deleted),"utterance_count":len(json.loads(transcript))} for oid,owner,tenant,revision,deleted,transcript in store.db.execute("SELECT id,owner,tenant,revision,deleted,transcript FROM notes ORDER BY id")}
        jobs=[{"job_id":seq,"note_id":oid,"revision":rev,"key":key,"artifact":json.loads(artifact)} for seq,oid,rev,key,artifact in store.db.execute("SELECT seq,note_id,revision,request_key,artifact FROM jobs ORDER BY seq")]
    return {"notes":notes,"jobs":jobs}
