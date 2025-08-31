// Buckets
async function loadBuckets(){
  const r = await fetch("/api/minio/buckets"); const d = await r.json();
  const sel = document.getElementById("bucketSel"); if(!sel) return; sel.innerHTML="";
  if(d.ok){ d.buckets.forEach(b=>{ const o=document.createElement("option"); o.value=b.name;o.innerText=b.name; sel.appendChild(o); }); }
  else{ document.getElementById("minioStatus").innerText = "Error: " + d.error; }
}
document.getElementById("bucketSel") && loadBuckets();

// List
document.getElementById("btnList")?.addEventListener("click", async (e)=>{
  e.preventDefault();
  const b=document.getElementById("bucketSel").value, p=document.getElementById("prefix").value||"";
  const r=await fetch(`/api/minio/list?bucket=${encodeURIComponent(b)}&prefix=${encodeURIComponent(p)}`); const d=await r.json();
  const body=document.getElementById("minioBody"); const table=document.getElementById("minioTable"); body.innerHTML="";
  if(d.ok){ d.objects.forEach(o=>{ const tr=document.createElement("tr");
    tr.innerHTML=`<td class="mono">${o.key}</td><td>${humanSize(o.size)}</td><td><button class="btn small" data-key="${o.key}">Load here</button></td>`;
    body.appendChild(tr); }); table.style.display=""; document.getElementById("minioStatus").innerText=`Found ${d.objects.length} object(s)`; }
  else { table.style.display="none"; document.getElementById("minioStatus").innerText="Error: "+d.error; }
  body.querySelectorAll("button").forEach(btn=>{
    btn.onclick=async ()=>{ const fd=new FormData(); const cur=new URLSearchParams(location.search).get("p")||"";
      fd.append("p",cur); fd.append("bucket",document.getElementById("bucketSel").value); fd.append("key",btn.dataset.key);
      btn.disabled=true; btn.innerText="Loading..."; const r=await fetch("/api/minio/copy",{method:"POST",body:fd}); const d=await r.json();
      if(d.ok){ location.reload(); } else { alert("Error: "+d.error); btn.disabled=false; btn.innerText="Load here"; } };
  });
});
document.querySelectorAll('.minioUpForm').forEach(f=>{
  f.addEventListener('submit', async (e)=>{
    e.preventDefault();
    const fd=new FormData(); fd.append('p',f.dataset.cur); fd.append('name',f.dataset.name);
    fd.append('bucket', document.getElementById("bucketSel")?.value || "");
    const btn=f.querySelector("button"); btn.disabled=true; btn.innerText="Uploading...";
    const r=await fetch("/api/minio/upload",{method:"POST",body:fd}); const d=await r.json();
    if(d.ok){ btn.innerText="Uploaded ✓"; setTimeout(()=>{btn.disabled=false;btn.innerText="Upload to MinIO";},2000); }
    else { alert("Error: "+d.error); btn.disabled=false; btn.innerText="Upload to MinIO"; }
  });
});
function humanSize(n){ const u=["B","KB","MB","GB","TB","PB"]; let i=0; n=Number(n); while(n>=1024&&i<u.length-1){n/=1024;i++;} return `${n.toFixed(1)} ${u[i]}`; }
