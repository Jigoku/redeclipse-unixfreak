import os,subprocess,sys,shutil
D=os.path.dirname(os.path.abspath(__file__)); ROOT=sys.argv[1]; IQM=sys.argv[2]; W=ROOT+"/unixfreak/models/sandworm"
os.makedirs(W,exist_ok=True)
for f in os.listdir(D+"/tex"): shutil.copyfile(D+"/tex/"+f,W+"/"+f)
for n in("head","body","tail"):
    for l in(0,1,2):
        p=f"{W}/{n}"+(f"/lod{l}" if l else ""); os.makedirs(p,exist_ok=True); u="../../" if l else "../"
        o=subprocess.run([IQM,p+"/mesh.iqm",f"{D}/{n}"+(f"_lod{l}" if l else "")+".iqe"],capture_output=True,text=True); print(n,l,(o.stdout+o.stderr).strip().splitlines()[-1])
        c=["iqmload mesh.iqm",'iqmpitch "" 1 // the whole piece tilts with its pitch: without this it only turns and rolls']
        if n!="tail": c+=["iqmtag Link tag_link // the rear joint, where the next piece's origin goes"]
        c+=["",f'iqmskin body "{u}diffuse.png" "{u}mask.png"',f'iqmbumpmap body "{u}norm.png"',f'iqmmixertex body "{u}mixer.png"','iqmenvmap body "skyboxes/skylump"',"iqmspec body 700"]
        if n=="head": c+=["",f'iqmskin eyes "{u}eyes.png" "{u}eyesmask.png"',"iqmmaterial eyes 4 // the fourth colour, so the eyes change apart from the body","iqmglow eyes 10 100 0.5 // from 10% to full and back every 2 seconds; solid surfaces show no change past 100","",'iqmanim "idle|mapmodel" "mesh.iqm:idle" 30','iqmanim "trigger on" "mesh.iqm:open" 30','iqmanim "trigger off" "mesh.iqm:bite" 30 // starts fully open']
        c+=["","mdlcolor -1","mdlscale 100","mdlcollide 0"]
        if not l: c+=["","mdllodpixels lod1 192","mdllodpixels lod2 64"]
        open(p+"/iqm.cfg","w").write("\n".join(c)+"\n")
