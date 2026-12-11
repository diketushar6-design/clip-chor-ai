import os,re,json,time
import requests
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel,HttpUrl
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request as GoogleRequest
from openai import OpenAI

SCOPES=["https://www.googleapis.com/auth/youtube.force-ssl"]
CID=os.getenv("GOOGLE_CLIENT_ID",""); CSECRET=os.getenv("GOOGLE_CLIENT_SECRET","")
REDIRECT=os.getenv("GOOGLE_REDIRECT_URI",""); OAI=os.getenv("OPENAI_API_KEY","")
MODEL=os.getenv("OPENAI_MODEL","gpt-4o-mini")
app=FastAPI(title="Clip Chor AI API",version="0.1.0")
app.add_middleware(CORSMiddleware,allow_origins=[os.getenv("FRONTEND_ORIGIN","https://diketushar6-design.github.io")],allow_methods=["*"],allow_headers=["*"])
creds=None; states={}
class Analyze(BaseModel):
    youtube_url:HttpUrl
    max_clips:int=8
    min_clip_seconds:int=15
    max_clip_seconds:int=60

def vid_id(url):
    patterns=[r"youtube\.com/watch\?.*v=([\w-]{11})",r"youtu\.be/([\w-]{11})",r"youtube\.com/shorts/([\w-]{11})",r"youtube\.com/embed/([\w-]{11})"]
    for p in patterns:
        m=re.search(p,str(url))
        if m:return m.group(1)
    raise HTTPException(400,"Valid YouTube video URL nahi mila.")
def auth_creds():
    if creds is None: raise HTTPException(401,"Pehle /auth/google se YouTube channel authorize karo.")
    if creds.expired and creds.refresh_token: creds.refresh(GoogleRequest())
    return creds
def stamp(s):
    s=s.replace(",","."); h,m,x=s.split(":"); return int(h)*3600+int(m)*60+float(x)
def parse_srt(raw):
    out=[]
    for block in re.split(r"\n\s*\n",raw.replace("\r","").strip()):
        lines=[x.strip() for x in block.split("\n") if x.strip()]
        tl=next((x for x in lines if "-->" in x),None)
        if not tl: continue
        a,b=[x.strip().split()[0] for x in tl.split("-->")]
        txt=re.sub(r"<[^>]+>"," "," ".join(lines[lines.index(tl)+1:])).strip()
        if txt:
            try: out.append({"start":stamp(a),"end":stamp(b),"text":txt})
            except: pass
    return out
@app.get("/")
def home(): return {"service":"Clip Chor AI API","status":"running"}
@app.get("/health")
def health(): return {"ok":True}
@app.get("/auth/status")
def auth_status(): return {"youtube_authorized":creds is not None}
@app.get("/auth/google")
def google_auth():
    if not all([CID,CSECRET,REDIRECT]): raise HTTPException(500,"Google OAuth env variables Render par set karo.")
    f=Flow.from_client_config({"web":{"client_id":CID,"client_secret":CSECRET,"auth_uri":"https://accounts.google.com/o/oauth2/auth","token_uri":"https://oauth2.googleapis.com/token","redirect_uris":[REDIRECT]}},scopes=SCOPES)
    f.redirect_uri=REDIRECT; url,state=f.authorization_url(access_type="offline",prompt="consent")
    states[state]=time.time(); return RedirectResponse(url)
@app.get("/auth/callback")
def callback(state:str,code:str):
    global creds
    if state not in states: raise HTTPException(400,"OAuth state expired. Try again.")
    states.pop(state,None)
    f=Flow.from_client_config({"web":{"client_id":CID,"client_secret":CSECRET,"auth_uri":"https://accounts.google.com/o/oauth2/auth","token_uri":"https://oauth2.googleapis.com/token","redirect_uris":[REDIRECT]}},scopes=SCOPES,state=state)
    f.redirect_uri=REDIRECT; f.fetch_token(code=code); creds=f.credentials
    return {"connected":True,"message":"YouTube account authorized. Ab /api/analyze try karo."}
@app.post("/api/analyze")
def analyze(body:Analyze):
    if not OAI: raise HTTPException(500,"OPENAI_API_KEY Render environment mein missing hai.")
    c=auth_creds(); video=vid_id(body.youtube_url)
    try:
        yt=build("youtube","v3",credentials=c,cache_discovery=False)
        vr=yt.videos().list(part="snippet",id=video).execute().get("items",[])
        if not vr: raise HTTPException(404,"Video nahi mila ya account ko access nahi hai.")
        title=vr[0]["snippet"].get("title","YouTube video")
        tracks=yt.captions().list(part="snippet",videoId=video).execute().get("items",[])
        if not tracks: raise HTTPException(422,"Accessible captions nahi mile. Video owner ko captions enable karne honge.")
        tracks.sort(key=lambda x:0 if x.get("snippet",{}).get("language") in ("hi","en") else 1)
        track=tracks[0]
        if c.expired and c.refresh_token: c.refresh(GoogleRequest())
        r=requests.get(f"https://youtube.googleapis.com/youtube/v3/captions/{track['id']}",params={"tfmt":"srt"},headers={"Authorization":f"Bearer {c.token}"},timeout=45)
        if r.status_code!=200: raise HTTPException(502,"Captions download nahi hue. Authorized owner/editor account se try karo.")
        segments=parse_srt(r.text)
    except HTTPException: raise
    except Exception as e: raise HTTPException(502,f"YouTube API error: {str(e)[:250]}")
    if not segments: raise HTTPException(422,"Captions empty ya unsupported format mein hain.")
    transcript="\n".join(f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}" for s in segments)[:90000]
    prompt=f"Timestamped transcript se maximum {body.max_clips} engaging short video moments suggest karo. Funny, surprising, emotional, useful, strong hook, gaming reactions prioritize karo. Speech invent mat karo. Har clip {body.min_clip_seconds}-{body.max_clip_seconds} seconds ka ho. JSON only: {{\"clips\":[{{\"start_seconds\":12.0,\"end_seconds\":48.0,\"hook\":\"opening hook\",\"reason\":\"why it works\",\"caption_title\":\"short title\",\"score\":90}}],\"overall_note\":\"short note\"}}. Timestamps transcript ke mutabik rakho. VIDEO: {title}\nTRANSCRIPT:\n{transcript}"
    try:
        res=OpenAI(api_key=OAI).chat.completions.create(model=MODEL,response_format={"type":"json_object"},messages=[{"role":"system","content":"Find compelling short-form moments from timestamped transcript. Never fabricate."},{"role":"user","content":prompt}],temperature=0.2,max_tokens=2200)
        result=json.loads(res.choices[0].message.content)
    except Exception as e: raise HTTPException(502,f"AI analysis failed: {str(e)[:250]}")
    return {"video_id":video,"video_title":title,"video_url":str(body.youtube_url),"caption_language":track.get("snippet",{}).get("language"),"clips":result.get("clips",[]),"overall_note":result.get("overall_note",""),"note":"Timestamp suggestions only, MP4 clips nahi. MP4 render ke liye creator-authorized video file/source chahiye."}
