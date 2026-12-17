document.addEventListener('submit',async e=>{
  e.preventDefault();
  const form=e.target;
  const button=e.submitter;
  if(button?.disabled)return;
  const body=new FormData(form,button);
  if(button)button.disabled=true;
  try {
    const response=await fetch(form.getAttribute('action'),{method:'POST',body,headers:{'X-Owner-Request':'1'},credentials:'same-origin',cache:'no-store'});
    if(response.redirected || response.status===401){location.replace('/');return;}
    if(![200,400,409,429].includes(response.status))throw Error();
    const page=new DOMParser().parseFromString(await response.text(),'text/html');
    page.querySelectorAll('script').forEach(node=>node.remove());
    document.body.replaceChildren(...page.body.childNodes);
    scrollTo(0,0);
  }catch{
    alert('Check the operation status before retrying. Refresh to see the current records.');
  }finally{if(button)button.disabled=false;}
});
