import type {Metadata} from 'next';
import {Providers} from '@/components/providers';
import {Shell} from '@/components/shell';
import './globals.css';
export const metadata:Metadata={title:'Project KARMA | Evidence-led project review',description:'Concession-agreement-driven infrastructure feasibility review',icons:{icon:'/favicon.svg'}};
export default function Layout({children}:{children:React.ReactNode}){return <html lang="en"><body><Providers><Shell>{children}</Shell></Providers></body></html>}
