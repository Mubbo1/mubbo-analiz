// Şikayetvar verisini kullanıcının tarayıcısından alır (Şikayetvar GitHub sunucularını engelliyor).
// Kullanım: tarayıcıda https://www.sikayetvar.com/ketench açıkken bu kod çalıştırılır. Veri AES ile şifrelenip
// GitHub yükleme sayfasına (data/sv_tmp.bin) taşınır; yüklenince sikayet-yukle iş akışı kendiliğinden işler.
const P={"Ketench": "/ketench", "UTT Basic": "/utt-basic", "Torias Man": "/torias-man", "Ferell Moda": "/ferell-moda", "Semih Kurtulmuş": "/semih-kurtulmus-fashion", "Abluka Online": "/abluka-online", "Bad Bear": "/bad-bear", "Bpm Wear": "/bpm-wear", "By London Butik": "/by-london-butik", "ByBasicMan": "/bybasicman", "Catch Jeans": "/catch-jeans", "David Gerenzo": "/david-gerenzo", "Flaw Wear": "/flaw-wear", "Forer Wear": "/forer-wear", "Gangown": "/gangown", "Giesto": "/giesto", "Grimelange": "/grimelange", "Hafka Giyim": "/hafka-giyim", "Kaft": "/kaft", "Livio Ferri": "/livio-ferri", "Madmext": "/madmext", "No 362 Clo": "/no-362-clo", "NOMARC": "/nomarc", "Outfit-Man": "/outfit-man", "Papel Giyim": "/papel-giyim", "Piedraman": "/piedraman", "Slatra": "/slatra", "Studio8 Online": "/studio8", "Tarz Cool": "/tarzcool", "Vamos Clo": "/vamos-clo", "Zaee Giyim": "/zaee", "Zafoni": "/zafoni"};
const out={}; const un=s=>{const t=document.createElement('textarea');t.innerHTML=s;return t.value};
for(const [m,y] of Object.entries(P)){try{const h=await (await fetch(y)).text();
const puan=h.match(/>(\d{1,3})<\/span><span[^>]*>\/100<\/span>/), deg=h.match(/(\d[\d.]*) değerlendirme/), say=h.match(/>([\d.]+) şikayet</);
const k=[];h.split('data-inp="Complaint_Card_Title"').slice(1).forEach(b=>{const bs=b.match(/href="([^"]+)">([^<]+)<\/a>/),tr=b.match(/data-inp="Date_Tooltip">([^<]+)</);if(bs&&bs[1]!=='/hakkimizda')k.push([un(bs[2]).trim(),bs[1],tr?tr[1]:null])});
out[m]={p:puan?+puan[1]:null,d:deg?+deg[1].replace(/\./g,''):0,s:say?+say[1].replace(/\./g,''):null,k:k.slice(0,10)};}catch(e){out[m]={e:String(e)}}
await new Promise(r=>setTimeout(r,700));}
const okunan=Object.values(out).filter(x=>x.k&&x.k.length).length;
if(okunan<5) throw new Error('Şikayetvar okunamadı: '+okunan);
const raw=new TextEncoder().encode(JSON.stringify(out));
const gz=new Uint8Array(await new Response(new Blob([raw]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());
// MB1 biçimi (scripts/tg_eslestir.py sifrele ile aynı): AES anahtarı deponun açık anahtarıyla (RSA-OAEP SHA-256) sarılır;
// yalnız GitHub'daki iş akışı (gizli anahtarla) açabilir, anahtar kimseye gösterilmez.
const PUB='MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAunBM3GMXra1XeorLaI4IWloYJHjqgVhvG6PWKAb//jiZcubqZV0tT/XNPULM8IsXt2jSWsMAgmZpTutIIRHDzsqaUkIY5D4efT58bE/J9ASpKAXUddXHuqmeN5wgRzp0cc7IeTrKZ8SDGGEnNmkm/00NQ3VOwfWcsLzLbu5VtJXgCRKWBuDCpDtosHVyTi8g7+Ygy5FhQYQwtU5Qg4jCdCdAdTUScPaRPcsnFOntVVNAjoDHpctcwgunwYBlQNDVR8kDQdHOh0QewLkKquZL+DAhbSSSqiqv9d9PJHU9sIna6uB6H7v/qw2A1MabHrWfYB7XzKfmdHU1gPfl4PnABwIDAQAB';
const der=Uint8Array.from(atob(PUB),c=>c.charCodeAt(0));
const rsa=await crypto.subtle.importKey('spki',der,{name:'RSA-OAEP',hash:'SHA-256'},false,['encrypt']);
const key=crypto.getRandomValues(new Uint8Array(32)), iv=crypto.getRandomValues(new Uint8Array(12));
const w=new Uint8Array(await crypto.subtle.encrypt({name:'RSA-OAEP'},rsa,key));
const ck=await crypto.subtle.importKey('raw',key,'AES-GCM',false,['encrypt']);
const ct=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv},ck,gz));
const all=new Uint8Array(5+w.length+12+ct.length); all.set([77,66,49,w.length>>8,w.length&255]); all.set(w,5); all.set(iv,5+w.length); all.set(ct,17+w.length);
let b='';all.forEach(c=>b+=String.fromCharCode(c));
setTimeout(()=>{location.href='https://github.com/Mubbo1/mubbo-analiz/upload/main/data#'+btoa(b)},300);
'okunan '+okunan
