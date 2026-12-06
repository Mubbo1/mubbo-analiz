// Şikayetvar verisini kullanıcının tarayıcısından alır (Şikayetvar GitHub sunucularını engelliyor).
// Kullanım: tarayıcıda https://www.sikayetvar.com/ketench açıkken bu kod çalıştırılır. Veri AES ile şifrelenip
// GitHub yükleme sayfasına (data/sv_tmp.bin) taşınır; dönen anahtar scripts/sikayet_yukle.py'ye verilir.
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
const key=crypto.getRandomValues(new Uint8Array(32)), iv=crypto.getRandomValues(new Uint8Array(12));
const ck=await crypto.subtle.importKey('raw',key,'AES-GCM',false,['encrypt']);
const ct=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv},ck,gz));
const all=new Uint8Array(12+ct.length); all.set(iv); all.set(ct,12);
let b='';all.forEach(c=>b+=String.fromCharCode(c));
setTimeout(()=>{location.href='https://github.com/Mubbo1/mubbo-analiz/upload/main/data#'+btoa(b)},300);
'okunan '+okunan+' anahtar '+[...key].map(x=>x.toString(16).padStart(2,'0')).join('')
