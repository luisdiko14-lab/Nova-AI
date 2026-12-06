const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
let selected = "nova-lite-1", catalog = [], imageTrained = false, imageUrl = null, accessCode = sessionStorage.getItem("novaAccessCode") || "", busy = false, activeProvider = "hf", providerKeys = Object.create(null);
const info = {
 "nova-lite-1": { icon:"✳", target:"30M target parameters", desc:"Compact multilingual assistant · NOVA-Lite training target" },
 "nova-thinking-1": { icon:"◇", target:"3B target parameters", desc:"Reasoning-focused model slot for maths, logic, and coding" },
 "nova-pro-1": { icon:"✧", target:"7B target class", desc:"General model slot for knowledge, conversation, and coding" }
};
function toast(text){const el=$("#toast");el.textContent=text;el.classList.add("show");clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.classList.remove("show"),3200)}
function view(name){$$(".view").forEach(x=>x.classList.toggle("active",x.id==="view-"+name));$$(".nav").forEach(x=>x.classList.toggle("active",x.dataset.view===name));$("#pageTitle").textContent=name==="image"?"Image Studio":name[0].toUpperCase()+name.slice(1);if(name==="chat")updateModel()}
async function api(path,options={}){const headers=new Headers(options.headers||{});headers.set("X-NOVA-Access",accessCode);if(options.body)headers.set("Content-Type","application/json");const response=await fetch(path,{...options,headers});const json=(response.headers.get("content-type")||"").includes("application/json")?await response.json():null;if(!response.ok){if(response.status===401)$("#accessOverlay").classList.remove("hidden");throw new Error(json?.detail||"Request failed ("+response.status+")")}return{response,json}}
const providerModels = {
 groq:[["openai/gpt-oss-120b","GPT OSS 120B · reasoning"],["openai/gpt-oss-20b","GPT OSS 20B · fast"],["llama-3.3-70b-versatile","Llama 3.3 70B"],["llama-3.1-8b-instant","Llama 3.1 8B"],["qwen/qwen3.8-27b","Qwen 3.8 27B"],["minimaxai/minimax-m2.7","MiniMax M2.7"],["groq/compound","Groq Compound · web search"]],
 gemini:[["gemini-4-argon","Gemini 4 Argon · reasoning"],["gemini-3.8-flash","Gemini 3.8 Flash"],["gemini-3.5-flash-lite","Gemini 3.5 Flash-Lite"],["gemini-3.1-pro-preview","Gemini 3.1 Pro"]],
 lambda:[["llama3.1-405b-instruct","Llama 3.1 405B (legacy catalog)"],["llama3.1-70b-instruct","Llama 3.1 70B (legacy catalog)"],["deepseek-r1","DeepSeek R1 (if enabled on account)"],["qwen2.5-72b-instruct","Qwen 2.5 72B (if enabled on account)"]]
};
function refreshProviderModels(){
 const p=$("#providerSelect").value, select=$("#providerModel");select.replaceChildren();
 (providerModels[p]||[]).forEach(([id,label])=>{const o=document.createElement("option");o.value=id;o.textContent=label;select.append(o)});
 if(p==="lambda"){$("#providerHint").textContent="Lambda's hosted inference API is a legacy option and may no longer accept new requests. Check your account/API availability."}
 else if(p==="hf"){$("#providerHint").textContent="Uses the NOVA server's configured Hugging Face preview. No personal provider key required."}
 else $("#providerHint").textContent="Key is memory-only. It is sent directly from this browser to the selected provider.";
 $("#providerKey").disabled=p==="hf";select.disabled=p==="hf";
}
function clearProviderKey(){const p=$("#providerSelect").value;delete providerKeys[p];$("#providerKey").value="";$("#providerHint").textContent="Key cleared from this tab's memory."}
async function directProviderChat(messages){
 const p=activeProvider,key=providerKeys[p],model=$("#providerModel").value,thinking=$("#thinkingToggle").checked,search=$("#webSearchToggle").checked;
 if(!key)throw new Error("Enter your "+p+" API key first.");
 if(p==="gemini"){
  const contents=messages.filter(m=>m.role!=="system").map(m=>({role:m.role==="assistant"?"model":"user",parts:[{text:m.content}]}));
  const body={contents,generationConfig:{maxOutputTokens:1024,temperature:.7}};
  if(thinking)body.generationConfig.thinkingConfig={thinkingBudget:8192};
  if(search)body.tools=[{google_search:{}}];
  const response=await fetch("https://generativelanguage.googleapis.com/v1beta/models/"+encodeURIComponent(model)+":generateContent",{method:"POST",headers:{"Content-Type":"application/json","x-goog-api-key":key},body:JSON.stringify(body)});
  const data=await response.json();if(!response.ok)throw new Error(data.error?.message||"Gemini request failed ("+response.status+")");
  const answer=(data.candidates?.[0]?.content?.parts||[]).filter(x=>x.text).map(x=>x.text).join("\n").trim();
  const sources=(data.candidates?.[0]?.groundingMetadata?.groundingChunks||[]).map(x=>x.web?.uri).filter(Boolean);
  return answer+(sources.length?"\n\nSources:\n"+[...new Set(sources)].slice(0,6).join("\n"):"");
 }
 const base=p==="groq"?"https://api.groq.com/openai/v1":"https://api.lambda.ai/v1";
 const useModel=search&&p==="groq"?"groq/compound":model;
 const body={model:useModel,messages,max_tokens:1024,temperature:.7};
 if(thinking&&p==="groq"&&useModel!=="groq/compound")body.reasoning_effort="high";
 if(search&&p==="lambda")throw new Error("Web search is not available on the legacy Lambda connector. Use Gemini or Groq Compound.");
 const response=await fetch(base+"/chat/completions",{method:"POST",headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json"},body:JSON.stringify(body)});
 const data=await response.json();if(!response.ok)throw new Error(data.error?.message||p+" request failed ("+response.status+")");
 return data.choices?.[0]?.message?.content||"The provider returned an empty response.";
}
function updateModel(){const m=info[selected],entry=catalog.find(x=>x.id===selected),trained=Boolean(entry?.is_nova_checkpoint);$("#chatModelDescription").textContent=m.desc+(trained?" · trained ZIP loaded":"");$("#activeModelIcon").textContent=m.icon;$("#activeModelName").textContent=selected.replaceAll("-"," ").replace(/\b\w/g,c=>c.toUpperCase());$("#activeModelTarget").textContent=m.target+(entry?(trained?" · local trained weights":" · preview: "+entry.preview_size):"");$("#activeTrainingStatus").textContent=trained?"Trained ZIP loaded":"Not trained";$("#activeInferenceMode").textContent=trained?"Local model":"Preview backend"}
function choose(id){if(!info[id])return;selected=id;$("#modelSelect").value=id;updateModel();toast("Selected "+id.replaceAll("-"," "))}
async function load(){try{const {json}=await api("/api/models");catalog=json.models;imageTrained=Boolean(json.image_model.is_nova_checkpoint);const grid=document.createElement("div");grid.className="runtime-grid";[...json.models,json.image_model].forEach(m=>{const item=document.createElement("div"),name=document.createElement("b"),status=document.createElement("small");item.className="runtime-item";name.textContent=m.name;status.textContent=m.inference_status+" · "+m.training_status;item.append(name,status);grid.append(item)});$("#runtimePanel").replaceChildren(grid);$("#inferenceStat").textContent=json.models.some(m=>m.is_nova_checkpoint)||imageTrained?"Trained":"Needs token";$("#inferenceFoot").textContent=json.models.some(m=>m.is_nova_checkpoint)||json.image_model.is_nova_checkpoint?"Trained ZIP runtime available":"Hosted provider configuration";$("#imageBackendNote").textContent=json.image_model.is_nova_checkpoint?"NOVA-Image trained ZIP loaded · local LoRA pipeline":"NOVA target: 1B · Current preview backend: FLUX.1 schnell (12B)";$("#connectionTitle").textContent="NOVA API online";$("#connectionDetail").textContent="Dashboard ready";$("#statusText").textContent="API online";updateModel()}catch(e){$("#connectionTitle").textContent="API needs setup";$("#connectionDetail").textContent=e.message;$("#statusText").textContent="Setup needed";$("#runtimePanel").textContent=e.message}}
async function start(){try{const h=await fetch("/api/health").then(r=>r.json());if(h.access_required&&!accessCode)$("#accessOverlay").classList.remove("hidden");else await load();if(!h.hf_token_configured&&!catalog.some(m=>m.is_nova_checkpoint)&&!imageTrained){$("#inferenceStat").textContent="Needs token";$("#inferenceFoot").textContent="Add HF_TOKEN for preview inference"}}catch(e){$("#connectionTitle").textContent="API unavailable";$("#connectionDetail").textContent=e.message;$("#statusText").textContent="Offline"}}
$("#accessForm").addEventListener("submit",async e=>{e.preventDefault();accessCode=$("#accessInput").value;try{await api("/api/models");sessionStorage.setItem("novaAccessCode",accessCode);$("#accessOverlay").classList.add("hidden");$("#accessError").textContent="";await load()}catch(err){$("#accessError").textContent=err.message}});
$$("[data-view]").forEach(b=>b.addEventListener("click",()=>view(b.dataset.view)));
$$("[data-pick-model]").forEach(b=>b.addEventListener("click",()=>{choose(b.dataset.pickModel);view("chat")}));
// Model, status, and provider controls.
$("#modelSelect").addEventListener("change",e=>choose(e.target.value));$("#refreshStatus").addEventListener("click",load);
$("#providerSelect").addEventListener("change",()=>{refreshProviderModels();$("#providerKey").value=providerKeys[$("#providerSelect").value]||""});
$("#providerKey").addEventListener("input",e=>{const p=$("#providerSelect").value;if(e.target.value)providerKeys[p]=e.target.value;else delete providerKeys[p]});
$("#clearProviderKey").addEventListener("click",clearProviderKey);
$("#applyProvider").addEventListener("click",()=>{const p=$("#providerSelect").value;if(p!=="hf"&&!providerKeys[p])return toast("Paste your API key first.");activeProvider=p;toast("Provider set for this tab: "+p);$("#providerHint").textContent=p==="hf"?"Using server-hosted HF preview.":"Connected for this tab only; key is not saved."});
refreshProviderModels();
window.addEventListener("pagehide",()=>{for(const k of Object.keys(providerKeys))delete providerKeys[k];});
$$("[data-prompt]").forEach(b=>b.addEventListener("click",()=>{$("#chatInput").value=b.dataset.prompt;view("chat");$("#chatInput").focus()}));
$$("[data-image-prompt]").forEach(b=>b.addEventListener("click",()=>{$("#imagePrompt").value=b.dataset.imagePrompt;$("#promptCount").textContent=b.dataset.imagePrompt.length+" / 2000"}));
$("#imagePrompt").addEventListener("input",()=>$("#promptCount").textContent=$("#imagePrompt").value.length+" / 2000");
function addBubble(role,text){const welcome=$(".welcome");if(welcome)welcome.remove();const row=document.createElement("div"),avatar=document.createElement("i"),body=document.createElement("div");row.className="bubble "+role;avatar.textContent=role==="user"?"You":"N";body.textContent=text;row.append(avatar,body);$("#chatMessages").append(row);$("#chatMessages").scrollTop=$("#chatMessages").scrollHeight}
$("#chatForm").addEventListener("submit",async e=>{e.preventDefault();if(busy)return;const input=$("#chatInput"),text=input.value.trim();if(!text)return;addBubble("user",text);input.value="";busy=true;$("#sendButton").disabled=true;$("#sendButton").textContent="Thinking…";try{const history=Array.from($("#chatMessages").querySelectorAll(".bubble")).slice(-20).map(x=>({role:x.classList.contains("user")?"user":"assistant",content:x.lastElementChild.textContent}));const systemMessage={role:"system",content:"You are NOVA, a helpful multilingual AI. Use English or Albanian as appropriate."};const answer=activeProvider==="hf"?(await api("/api/chat",{method:"POST",body:JSON.stringify({model:selected,messages:history,max_new_tokens:512,temperature:.7})})).json.answer:await directProviderChat([systemMessage,...history]);addBubble("assistant",answer)}catch(err){addBubble("assistant","Preview request failed: "+err.message)}finally{busy=false;$("#sendButton").disabled=false;$("#sendButton").textContent="Send ↑";input.focus()}});
$("#chatInput").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("#chatForm").requestSubmit()}});
$("#imageForm").addEventListener("submit",async e=>{e.preventDefault();const prompt=$("#imagePrompt").value.trim();if(prompt.length<3)return toast("Enter a longer prompt first.");const button=$("#generateButton");button.disabled=true;button.textContent="Generating…";$("#canvasStatus").textContent="Generating image";try{const {response}=await api("/api/image",{method:"POST",body:JSON.stringify({prompt})});const blob=await response.blob();if(imageUrl)URL.revokeObjectURL(imageUrl);imageUrl=URL.createObjectURL(blob);const img=document.createElement("img");img.src=imageUrl;img.alt=prompt;$("#imageCanvas").replaceChildren(img);$("#canvasStatus").textContent="Image generated";$("#downloadImage").disabled=false;toast("Image generated.")}catch(err){$("#canvasStatus").textContent="Generation failed";toast(err.message)}finally{button.disabled=false;button.textContent="✧ Generate image →"}});
$("#downloadImage").addEventListener("click",()=>{if(!imageUrl)return;const a=document.createElement("a");a.href=imageUrl;a.download="nova-image-preview.png";a.click()});
start();
