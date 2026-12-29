const cache = new Map();
const pending = new Map();
const runs = new Map();
let engine, seq=0, indicator;
let localActive=false;
const json=(value,code=200)=>Response.json(value,{status:code});
const artifact=(name)=>fetch(new URL("demo/"+name,document.baseURI));
function load(name) {
  if(!cache.has(name)) cache.set(name,artifact(name+".json").then(r=>{
    if(!r.ok)throw new Error("Demo assets unavailable. Refresh to try again.");
    return r.json();
  }).catch(e=>{cache.delete(name);throw e}));
  return cache.get(name);
}

function show(label){
  if(!indicator){
    indicator=document.createElement("div");
    indicator.setAttribute("role","status");
    indicator.className="ha-web-compute";
    document.body.appendChild(indicator);
  }
  indicator.textContent=label;
  indicator.hidden=!label;
}

function reset(message){
  engine?.terminate();
  engine=null;
  for(const request of pending.values())request.resolve(json({message,error:message,status:"error"},503));
  pending.clear();
  show("");
}

function query(path,method,body,progress){
  if(!engine && localActive)
    return Promise.resolve(json({message:"The local session ended. Clear the file and reopen it."},410));
  if(!engine){
    engine=new Worker(new URL("worker.mjs", document.baseURI),{type:"module"});
    engine.onerror=()=>reset("Python could not start. Check your connection and reload.");
    engine.onmessage=({data:r})=>{
      const task=pending.get(r.id);
      if(!task)return;
      if(r.label){show(r.label);return}
      if(r.step){task.progress?.(r.step,r.progress);return}
      pending.delete(r.id);
      if(!pending.size)show("");
      task.resolve(r.error ? json({message:r.error,error:r.error,status:"error"},503)
        :new Response(r.data,{status:r.code,headers:{"Content-Type":r.mime}}));
    };
  }
  if(!pending.size)show("Preparing calculation…");
  return new Promise(resolve=>{
    const id=++seq;
    pending.set(id,{resolve,progress});
    engine.postMessage({id,path,method,body});
  });
}

async function browse(params,explorer){
  let rows=await load("rows");
  const q=(params.get("search")||"").trim().toLowerCase();
  if(q)rows=rows.filter(r=>Object.values(r).some(v=>String(v).toLowerCase().includes(q)));
  const filters=JSON.parse(params.get("filters")||"[]");
  for(const {column,op,value} of filters){
    const expected=String(value??"").trim().toLowerCase();
    rows=rows.filter(r=>{
      const v=r[column], text=String(v).trim().toLowerCase();
      if(op==="missing")return v==null;
      if(op==="present")return v!=null;
      if(v==null)return false;
      if(op==="contains")return text.includes(expected);
      const a=typeof v==="number"?v:text;
      const b=typeof v==="number"?Number(expected):expected;
      return {eq:a===b,ne:a!==b,gt:a>b,gte:a>=b,lt:a<b,lte:a<=b}[op];
    });
  }
  const sort=params.get("sort");
  if(sort){
    const dir=params.get("direction")==="desc"?-1:1;
    rows=rows.slice().sort((a,b)=>dir*(a[sort]<b[sort]?-1:a[sort]>b[sort]?1:0));
  }
  const selected=params.getAll("field");
  if(selected.length)rows=rows.map(row=>Object.fromEntries(selected.map(n=>[n,row[n]])));
  const schema=await load("schema");
  const fields=schema.fields.filter(f=>!selected.length||selected.includes(f.name));
  if(params.get("export")==="csv"){
    const cell=t=>'"'+String(t??"").replaceAll('"','""')+'"';
    const names=fields.map(f=>f.name);
    const content=[names.map(cell).join(","),...rows.map(r=>names.map(k=>cell(r[k])).join(","))].join("\r\n");
    return new Response("\ufeff"+content,{headers:{"Content-Type":"text/csv"}});
  }
  const summaries=explorer?fields.map(f=>{
    const vals=rows.map(r=>r[f.name]).filter(v=>v!=null);
    const info={name:f.name,dtype:f.dtype,distinct:new Set(vals).size,missing:rows.length-vals.length};
    if(f.kind==="numeric"&&vals.length){
      vals.sort((a,b)=>a-b);
      const count=vals.length,mean=vals.reduce((a,b)=>a+b,0)/count;
      Object.assign(info,{mean,minimum:vals[0],maximum:vals[count-1],median:(vals[Math.floor(count/2)]+vals[Math.floor((count-1)/2)])/2,
        sd:count>1?Math.sqrt(vals.reduce((s,v)=>s+(v-mean)**2,0)/(count-1)):null});
    }
    return info;
  }):[];
  const size=Math.max(1,Math.min(100,Number(params.get("per_page"))||10));
  const pages=Math.max(1,Math.ceil(rows.length/size)), page=Math.max(1,Math.min(pages,Number(params.get("page"))||1));
  return json({status:"success",page,total_pages:pages,per_page:size,total_records:rows.length,records:rows.slice((page-1)*size,page*size),
    dataset_name:schema.name,fields:summaries});
}

async function launch(body) {
  const id=String(++seq);
  const run={status:"queued",progress:0,step:"Loading engine"};
  runs.set(id,run);
  while(runs.size>20)runs.delete(runs.keys().next().value);
  (async()=>{
    const res=await query("/api/runs","POST",body,(step,progress)=>Object.assign(run,{step,progress,status:"running"}));
    if(run.status==="cancelled")return;
    const value=await res.json();
    if(!res.ok)throw Error(value.message);
    run.key=value.id;
    const finished=await (await query("/api/runs/"+value.id,"GET")).json();
    if(!finished.run)throw Error(finished.message);
    Object.assign(run,finished.run);
  })().catch(e=>{if(run.status!=="cancelled")Object.assign(run,{status:"failed",message:e.message})});
  return json({status:"success",id},202);
}

export async function dispatch(path,{method="GET",body,signal}={}){
  signal?.throwIfAborted();
  const {pathname,searchParams}=new URL(path,location.origin);
  const route=pathname.replace(/^\/api\//,"");
  const last=route.split("/").at(-1);
  if(route==="browser/inspect" || route==="browser/version"){
    const file=body.get("file");
    if(localActive || !(file instanceof File) || !file.size || file.size>5*1024*1024)
      return json({message:"Choose one nonempty file up to 5 MiB."},400);
    const settings=body.get("settings") || "{}";
    const result=await query(route,method,{file,settings});
    if(result.ok && route==="browser/version" && JSON.parse(settings).approve===true){
      localActive=true;
      runs.clear();
      window.dispatchEvent(new Event("ha-local-dataset"));
    }
    return result;
  }
  if(route==="runs")return launch(body);
  if(route.startsWith("runs/")){
    const run=runs.get(last);
    if(!run)return json({message:"Run expired. Repeat the workflow."},404);
    if(method==="DELETE"&&["running","queued"].includes(run.status)){
      run.status="cancelled";
      // A local worker also owns the only copy of the active data. Ignore the
      // cancelled result, but keep the worker for the next calculation.
      if(!localActive)reset("Workflow cancelled.");
    }
    return json({status:"success",run});
  }
  // Once a file is active, never answer with a synthetic snapshot or submit a
  // search string, filter, filename or field name to the static host.
  if(method==="GET"){
    if(localActive && route!=="workspace"){
      const result=await query(path,method);
      signal?.throwIfAborted();
      return result;
    }
    if(route==="records"||route==="explorer")return browse(searchParams,route==="explorer");
    if(route==="schema"&&searchParams.get("source")==="study")return json(await load("study"));
    if(route.startsWith("reports/statistics/"))return artifact("statistics."+(last==="csv"?"zip":"pdf"));
    return json(await load(last));
  }
  const config=body?JSON.parse(body):{};
  if(!localActive && route.includes("custom-statistics")){
    const v=await load("variables");
    const level=Math.round(config.confidence*100);
    if([90,95,99].includes(level) && JSON.stringify(config.numeric_variables)===JSON.stringify(v.numeric_variables)
      &&JSON.stringify(config.group_variables)===JSON.stringify(v.categorical_variables)){
      return last==="custom-statistics"?json(await load("custom-"+level))
        :artifact("custom-"+level+"-export."+(last==="csv"?"zip":last));
    }
  }
  if(!localActive && route.startsWith("figures/")){
    const f=config.figure;
    if(config.source!=="study"&&!config.filters?.length&&f?.kind==="Horizontal bar"&&f.x==="department"&&!f.y&&!f.group&&
        f.dark&&f.palette==="Marigold"&&f.labels&&!f.title&&!f.xlabel&&!f.ylabel&&Number(f.width)===10&&Number(f.height)===6){
      return artifact("departments."+(last==="preview"?"png":last==="png"?"print.png":last));
    }
  }
  if(config.topic==="Workflow"){
    const key=runs.get(config.run)?.key;
    if(!key)return json({message:"Repeat the workflow to regenerate this report."},410);
    body=JSON.stringify({...config,run:key});
  }
  if(!/^(compute|exports\/|figures\/|analytics\/custom-statistics|reports\/custom-statistics\/)/.test(route))
    return json({message:"This operation requires a private project."},403);
  const result=await query(path,method,body);
  signal?.throwIfAborted();
  return result;
}
