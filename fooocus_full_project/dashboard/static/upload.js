// Classic upload with progress
const form = document.getElementById("uploadForm");
const input = document.getElementById("fileInput");
const bar = document.getElementById("progressBar");
const text = document.getElementById("progressText");
if(form){
  form.onsubmit = (e)=>{
    e.preventDefault();
    const file = input.files[0]; if(!file) return;
    const fd = new FormData(form); const xhr = new XMLHttpRequest();
    xhr.open("POST", "/upload", true); bar.style.display = "block"; bar.value = 0; text.innerText = "Uploading... 0%";
    xhr.upload.onprogress = (ev)=>{ if(ev.lengthComputable){ const pct=Math.round(ev.loaded*100/ev.total);
      bar.value=pct; const gbDone=(ev.loaded/1e9).toFixed(2); const gbAll=(ev.total/1e9).toFixed(2);
      text.innerText = `Uploading... ${pct}% (${gbDone} / ${gbAll} GB)`; } };
    xhr.onload = ()=>{ if(xhr.status===200){ text.innerText="Upload complete"; setTimeout(()=>location.reload(),800); }
      else{ text.innerText="Error: "+xhr.status+" "+xhr.statusText; } };
    xhr.onerror = ()=> text.innerText = "Network error";
    xhr.send(fd);
  };
}
