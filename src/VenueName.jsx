import React,{useEffect,useId,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {shortVenue} from './venue-label.js';

export function tooltipPosition(rect,viewportWidth,viewportHeight){
 const width=Math.min(340,Math.max(1,viewportWidth-32));
 const left=Math.max(16,Math.min(rect.left,viewportWidth-width-16));
 return rect.top>120?{position:'fixed',left,width,bottom:viewportHeight-rect.top+9}
  :{position:'fixed',left,width,top:rect.bottom+9};
}

export default function VenueName({values=[],className='',as:Element='strong'}){
 const names=values.filter(v=>typeof v==='string'&&v.trim());
 const fullName=names.join(' · '),label=names.map(shortVenue).join(' · ')||'—';
 const [open,setOpen]=useState(false),[position,setPosition]=useState({});
 const trigger=useRef(null),popup=useRef(null),timer=useRef(null),id=useId();
 const cancelClose=()=>clearTimeout(timer.current);
 function show(){
  cancelClose();
  if(!fullName||!trigger.current)return;
  setPosition(tooltipPosition(trigger.current.getBoundingClientRect(),window.innerWidth,window.innerHeight));
  setOpen(true);
 }
 function hideSoon(){cancelClose();timer.current=setTimeout(()=>setOpen(false),120);}
 useEffect(()=>()=>clearTimeout(timer.current),[]);
 useEffect(()=>{
  if(!open)return;
  const outside=e=>{if(!trigger.current?.contains(e.target)&&!popup.current?.contains(e.target))setOpen(false)};
  const escape=e=>{if(e.key==='Escape')setOpen(false)};
  const scroll=e=>{if(!popup.current?.contains(e.target))setOpen(false)};
  const resize=()=>setOpen(false);
  document.addEventListener('pointerdown',outside);
  document.addEventListener('keydown',escape);
  window.addEventListener('scroll',scroll,true);
  window.addEventListener('resize',resize);
  return()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape);window.removeEventListener('scroll',scroll,true);window.removeEventListener('resize',resize)};
 },[open]);
 return <Element className={className+' venue-name'}>
  {fullName?<button ref={trigger} type="button" className="venue-name-trigger" aria-label={fullName} aria-describedby={open?id:undefined}
   onPointerEnter={e=>{if(e.pointerType==='mouse')show()}} onPointerLeave={e=>{if(e.pointerType==='mouse')hideSoon()}}
   onFocus={show} onBlur={hideSoon} onClick={show}>{label}</button>:label}
  {open&&typeof document!=='undefined'&&createPortal(<div ref={popup} id={id} role="tooltip" className="venue-name-tooltip" style={position}
   onPointerEnter={cancelClose} onPointerLeave={hideSoon}>{fullName}</div>,document.body)}
 </Element>;
}
