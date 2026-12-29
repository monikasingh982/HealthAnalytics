import { loadPyodide } from "./runtime/pyodide.mjs";

let python, current, serial = Promise.resolve();
const status = (label) => self.postMessage({id:current,label});
self.reportStage = (step,progress) => self.postMessage({id:current,step,progress});

async function initialize() {
  status("Starting the in-browser Python engine…");
  const [py,archive] = await Promise.all([
    loadPyodide({ indexURL: new URL("./runtime/",self.location.href).href }),
    fetch("./research.zip").then(r => {
      if (!r.ok) throw new Error("Failed to load research bundle");
      return r.arrayBuffer();
    })
  ]);
  status("Loading scientific libraries for this browser…");
  await py.loadPackage(["pandas","scipy","threadpoolctl","sqlalchemy","markupsafe","pillow","tzdata"]);
  py.unpackArchive(archive,"zip");
  py.runPython("exec(open('web/bootstrap.py',encoding='utf-8').read())");
  return py;
}

async function processRequest({id,path,method,body}) {
  current=id;
  try {
    python ||= await initialize();
    const fileRequest=path.startsWith("browser/");
    const config=!fileRequest && body ? JSON.parse(body) : {};
    const extra=[];
    if(path.startsWith("/api/figures/")||config.stages?.includes("Figure"))extra.push("matplotlib");
    if(path.endsWith("/docx"))extra.push("lxml");
    if(config.op==="suggest" || config.analysis?.indicator==="Forecast" ||
       ["Binary classification","Continuous prediction","PCA","Factor analysis","K-means","Hierarchical","DBSCAN","Isolation forest","Matched comparison"].includes(config.analysis?.method) ||
       ["PCA","ROC","Precision-recall"].includes(config.figure?.kind))extra.push("scikit-learn");
    if(config.analysis || config.figure?.kind==="Kaplan-Meier")extra.push("statsmodels");
    if(extra.length){
      status("Preparing analysis tools…");
      await python.loadPackage(extra);
    }
    status(fileRequest ? "Checking the file in this tab…" : "Computing in your browser…");
    const dispatch=python.globals.get(fileRequest ? "local_file" : "dispatch");
    let reply;
    try{
      if(fileRequest){
        const bytes = new Uint8Array(await body.file.arrayBuffer());
        reply=dispatch(path.slice("browser/".length),body.file.name,bytes,body.settings);
      }else{
        reply=dispatch(method,path,body||"");
      }
      const [code,mime,data]=reply.toJs();
      self.postMessage({id,code,mime,data},[data.buffer]);
    }finally{
      reply?.destroy();
      dispatch.destroy();
    }
  }catch{
    self.postMessage({id,error:"The browser calculation could not finish. Reload in a current desktop browser and try again."});
  }
}
self.onmessage=({data})=>{serial=serial.then(()=>processRequest(data))};
