import argparse,os,plistlib,shutil,subprocess,sys,tempfile
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(ROOT,"Install"))
import package_files
# Builds "LOYA NG.app" (and optionally a .dmg) for macOS: the macOS counterpart of tools/build_deb.py.
# The bundle carries the same shipped files as the .deb in Contents/Resources/loya; Install/macos/loya_ng_launcher.py
# copies them to ~/Library/Application Support/LOYA NG on the first start and runs RunLOYA.py there.
# Everything is built on this Mac. The bundle is ad-hoc signed (no certificate, no identity), extended attributes are
# cleared and no .DS_Store is written, so the app carries nothing about the machine that built it.
APP_NAME=package_files.APP_NAME
BUNDLE_ID="io.github.loya-ng"
EXECUTABLE=APP_NAME
# Local, per-machine leftovers a macOS checkout can hold beside the shipped files.
MAC_LOCAL_TOP=(".venv_macos",".iconbuild",".write_test")
def mac_shipped_files(source):
    files=[]
    for relative_path in package_files.shipped_files(source):
        top=relative_path.split("/")[0]
        if top in MAC_LOCAL_TOP or top.startswith(".venv") or top.endswith(".app") or top.endswith(".command"):continue
        files.append(relative_path)
    return files
def info_plist(version):
    return {
        "CFBundleName":APP_NAME,"CFBundleDisplayName":APP_NAME,"CFBundleIdentifier":BUNDLE_ID,
        "CFBundleVersion":version,"CFBundleShortVersionString":version,"CFBundleExecutable":EXECUTABLE,
        "CFBundleIconFile":"LOYA","CFBundlePackageType":"APPL","CFBundleInfoDictionaryVersion":"6.0",
        "LSApplicationCategoryType":"public.app-category.developer-tools","LSMinimumSystemVersion":"11.0",
        "NSHighResolutionCapable":True,
    }
DMG_TIMEOUT=300
def run(command,timeout=None):
    try:result=subprocess.run(command,capture_output=True,text=True,timeout=timeout,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired:raise RuntimeError("%s did not finish within %d seconds"%(command[0],timeout))
    if result.returncode!=0:raise RuntimeError("%s failed: %s"%(command[0],(result.stderr or result.stdout).strip()))
    return result
def make_zip(app,target):
    """Fallback archive when no disk image can be made: data only, no extended attributes, resource forks or ACLs."""
    if os.path.exists(target):os.remove(target)
    run(["ditto","-c","-k","--keepParent","--norsrc","--noextattr","--noacl",app,target])
    return target
PNG_SIGNATURE=b"\x89PNG\r\n\x1a\n"
PNG_KEEP=frozenset((b"IHDR",b"PLTE",b"tRNS",b"IDAT",b"IEND",b"sRGB"))
def strip_png_metadata(path):
    """Keep only the chunks that draw the image. sips writes an eXIf chunk and source art can carry text, time or
    provenance (C2PA caBX) chunks; none of that belongs in a shipped icon."""
    import struct
    with open(path,"rb") as handle:data=handle.read()
    if data[:8]!=PNG_SIGNATURE:raise ValueError("Not a PNG: "+path)
    out=[PNG_SIGNATURE];i=8;dropped=[]
    while i+8<=len(data):
        length,=struct.unpack(">I",data[i:i+4]);kind=data[i+4:i+8];end=i+12+length
        if kind in PNG_KEEP:out.append(data[i:end])
        else:dropped.append(kind.decode("latin1"))
        i=end
        if kind==b"IEND":break
    with open(path,"wb") as handle:handle.write(b"".join(out))
    return dropped
def strip_png_bytes(data):
    import struct
    out=[PNG_SIGNATURE];i=8
    while i+8<=len(data):
        length,=struct.unpack(">I",data[i:i+4]);kind=data[i+4:i+8];end=i+12+length
        if kind in PNG_KEEP:out.append(data[i:end])
        i=end
        if kind==b"IEND":break
    return b"".join(out)
def strip_icns_metadata(path):
    """iconutil re-encodes every image and writes an eXIf chunk again, so clean the PNGs inside the finished .icns."""
    import struct
    with open(path,"rb") as handle:data=handle.read()
    if data[:4]!=b"icns":raise ValueError("Not an icns file: "+path)
    entries=[];i=8
    while i+8<=len(data):
        kind=data[i:i+4];length,=struct.unpack(">I",data[i+4:i+8]);body=data[i+8:i+length]
        if body[:8]==PNG_SIGNATURE:body=strip_png_bytes(body)
        entries.append(kind+struct.pack(">I",len(body)+8)+body)
        i+=length
    payload=b"".join(entries)
    with open(path,"wb") as handle:handle.write(b"icns"+struct.pack(">I",len(payload)+8)+payload)
def make_icns(png,target):
    """Icon set from Assets/logox.png with the macOS tools sips and iconutil, every image stripped of metadata."""
    work=tempfile.mkdtemp(prefix="loya-icon-")
    try:
        iconset=os.path.join(work,"LOYA.iconset")
        os.makedirs(iconset)
        for size in (16,32,128,256,512):
            for scale in (1,2):
                pixels=size*scale
                name="icon_%dx%d%s.png"%(size,size,"@2x" if scale==2 else "")
                run(["sips","-z",str(pixels),str(pixels),png,"--out",os.path.join(iconset,name)])
                strip_png_metadata(os.path.join(iconset,name))
        run(["iconutil","-c","icns",iconset,"-o",target])
        strip_icns_metadata(target)
    finally:shutil.rmtree(work,ignore_errors=True)
def copy_file(source,target,mode):
    os.makedirs(os.path.dirname(target),exist_ok=True)
    shutil.copyfile(source,target)  # data only: no extended attributes or resource forks from the checkout
    os.chmod(target,mode)
def stage(source,app,version=None,icon=True):
    version=version or package_files.read_version(source)
    if not version:raise ValueError("No version in Cores/Update/CurrentVersion.info under "+source)
    if os.path.exists(app):package_files.remove_all(app)
    contents=os.path.join(app,"Contents")
    payload=os.path.join(contents,"Resources","loya")
    files=mac_shipped_files(source)
    for relative_path in files:copy_file(os.path.join(source,*relative_path.split("/")),os.path.join(payload,*relative_path.split("/")),0o644)
    stamp=version+"-"+package_files.files_stamp(source,files)[:16]
    package_files.write_json(os.path.join(payload,package_files.PACKAGE_NAME),{"version":version,"stamp":stamp,"files":files})
    copy_file(os.path.join(source,"Install","macos","LOYA-NG-launcher.sh"),os.path.join(contents,"MacOS",EXECUTABLE),0o755)
    with open(os.path.join(contents,"Info.plist"),"wb") as handle:plistlib.dump(info_plist(version),handle)
    with open(os.path.join(contents,"PkgInfo"),"w",encoding="ascii") as handle:handle.write("APPL????")
    if icon:make_icns(os.path.join(source,"Assets","logox.png"),os.path.join(contents,"Resources","LOYA.icns"))
    for current,directories,names in os.walk(app):
        os.chmod(current,0o755)
        for name in names:
            if name==".DS_Store":os.remove(os.path.join(current,name))
    return {"version":version,"stamp":stamp,"files":len(files),"app":app}
def sign(app):
    run(["xattr","-cr",app])
    run(["codesign","--force","--deep","--sign","-",app])  # ad-hoc: no certificate, no identity
    run(["codesign","--verify","--deep","--strict",app])
def make_dmg(app,target):
    work=tempfile.mkdtemp(prefix="loya-dmg-")
    try:
        run(["ditto","--norsrc","--noextattr",app,os.path.join(work,os.path.basename(app))])
        os.symlink("/Applications",os.path.join(work,"Applications"))
        if os.path.exists(target):os.remove(target)
        # A wedged diskimages-helper makes hdiutil wait forever, so it gets a deadline.
        run(["hdiutil","create","-quiet","-volname",APP_NAME,"-srcfolder",work,"-fs","HFS+","-format","UDZO","-ov",target],timeout=DMG_TIMEOUT)
    finally:shutil.rmtree(work,ignore_errors=True)
    subprocess.run(["xattr","-c",target],capture_output=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return target
def build(source,output,version=None,dmg=True):
    if sys.platform!="darwin":raise RuntimeError("Build LOYA NG.app on macOS (it needs sips, iconutil, codesign and hdiutil).")
    os.makedirs(output,exist_ok=True)
    app=os.path.join(output,APP_NAME+".app")
    info=stage(source,app,version)
    sign(app)
    if dmg:
        target=os.path.join(output,"LOYA-NG_%s_macos.dmg"%info["version"])
        try:info.update({"dmg":make_dmg(app,target),"size":os.path.getsize(target)})
        except RuntimeError as error:
            if os.path.exists(target):os.remove(target)
            info["dmg_error"]=str(error)
    if not info.get("dmg"):
        target=os.path.join(output,"LOYA-NG_%s_macos.zip"%info["version"])
        info.update({"zip":make_zip(app,target),"size":os.path.getsize(target)})
    return info
def main(argv=None):
    parser=argparse.ArgumentParser(description="Build LOYA NG.app and a .dmg for macOS.")
    parser.add_argument("--source",default=ROOT,help="LOYA NG folder to package (default: this checkout)")
    parser.add_argument("--output",default=os.path.join(ROOT,"dist"),help="Folder for the app and .dmg (default: dist)")
    parser.add_argument("--version",default=None,help="App version (default: Cores/Update/CurrentVersion.info)")
    parser.add_argument("--no-dmg",action="store_true",help="Build only LOYA NG.app")
    arguments=parser.parse_args(argv)
    try:info=build(os.path.abspath(arguments.source),os.path.abspath(arguments.output),arguments.version,not arguments.no_dmg)
    except (OSError,RuntimeError,ValueError) as error:
        print("Error: %s"%error)
        return 1
    print("Built %s (%d files)"%(info["app"],info["files"]))
    if info.get("dmg"):print("Built %s (%.1f MB)"%(info["dmg"],info["size"]/1048576))
    if info.get("dmg_error"):print("No .dmg: %s"%info["dmg_error"])
    if info.get("zip"):print("Built %s (%.1f MB)"%(info["zip"],info["size"]/1048576))
    return 0
if __name__=="__main__":raise SystemExit(main())
