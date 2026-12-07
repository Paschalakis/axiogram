(function(){
 var me=document.currentScript||document.querySelector("script[data-sym]");
 var SYM=me.getAttribute("data-sym"), dec=+me.getAttribute("data-dec")||2;
 function nf(v,d){try{return v==null||isNaN(v)?"—":v.toLocaleString("el-GR",{minimumFractionDigits:d,maximumFractionDigits:d})}catch(e){return String(v)}}
 function cap(v){if(!v)return "—";return v>=1e9?nf(v/1e9,2)+" δισ. €":v>=1e6?nf(v/1e6,2)+" εκατ. €":nf(v,0)+" €"}
 function set(id,t,cls){var e=document.getElementById(id);if(!e)return;e.textContent=t;if(cls)e.className=cls}
 fetch("../../data.json?t="+Math.floor(Date.now()/6e5)).then(function(r){return r.json()}).then(function(j){
  var s=(j.stocks||[]).filter(function(x){return x.sym===SYM})[0];
  if(!s)return;
  set("px",nf(s.price,dec)+" €");
  var c=s.chg;
  set("ch",(c>0?"+":"")+nf(c,2)+"%",c>0?"ch up":c<0?"ch dn":"ch");
  if(s.mcap)set("mcap",cap(s.mcap));
  var d=new Date(j.updated);
  set("asof","Τελευταία ενημέρωση: "+(isNaN(d)?"—":d.toLocaleString("el-GR",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit",timeZone:"Europe/Athens"}))+" · τιμές με καθυστέρηση έως 15 λεπτά");
 }).catch(function(){});
 fetch("../../screener.json?t="+Math.floor(Date.now()/36e5)).then(function(r){return r.json()}).then(function(j){
  var i=j.cols.indexOf("k"),row=null,k;
  for(k=0;k<j.gr.length;k++)if(j.gr[k][i]===SYM){row=j.gr[k];break}
  if(!row)return;
  var o={};j.cols.forEach(function(c,n){o[c]=row[n]});
  [["pe",2,""],["pb",2,""],["dy",2,"%"],["roe",1,"%"],["beta",2,""],["ytd",1,"%"],["y",1,"%"]].forEach(function(f){
   var e=document.getElementById("f_"+f[0]);if(e)e.textContent=o[f[0]]==null?"—":nf(o[f[0]],f[1])+f[2];
  });
 }).catch(function(){});
})();