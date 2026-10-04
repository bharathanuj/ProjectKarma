export async function api<T=any>(path:string, options:RequestInit={}):Promise<T>{
 const response=await fetch('/api/v1'+path,{credentials:'same-origin',...options,headers:{...(options.body instanceof FormData?{}:{'Content-Type':'application/json'}),...options.headers}});
 if(!response.ok){let message='Request failed';try{const data=await response.json();message=typeof data.detail==='string'?data.detail:JSON.stringify(data.detail)}catch{message=await response.text().catch(()=>message)}throw new Error(message)}
 return response.json();
}
export const post=(path:string,data:unknown)=>api(path,{method:'POST',body:JSON.stringify(data)});
export const silos=[['A','Definition & Need'],['B','Feasibility & Readiness'],['C','Procurement & Commercial'],['D','Financing & Baseline'],['E','Execution & Performance'],['F','Commercial Performance & Operations'],['G','Closure & Terminal Value']];
export const date=(value:string)=>new Date(value).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});
