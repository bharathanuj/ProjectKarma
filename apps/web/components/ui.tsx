import {ArrowUpRight,LoaderCircle} from 'lucide-react';
export function Badge({children,tone='neutral'}:{children:React.ReactNode,tone?:string}){return <span className={'badge '+tone}>{children}</span>}
export function ErrorBox({error}:{error:unknown}){return error?<div role="alert" className="error">{error instanceof Error?error.message:String(error)}</div>:null}
export function Loading(){return <div className="loading"><LoaderCircle size={20} className="spin"/> Loading project records…</div>}
export function Empty({title,children}:{title:string,children?:React.ReactNode}){return <div className="empty"><ArrowUpRight size={28}/><h3>{title}</h3><p>{children}</p></div>}
export function Heading({eyebrow,title,children,action}:{eyebrow:string,title:string,children?:React.ReactNode,action?:React.ReactNode}){return <header className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{children&&<p>{children}</p>}</div>{action}</header>}
