import importlib.util,json,os,plistlib,sys,tempfile,unittest
from _isolate import ROOT
sys.path.insert(0,os.path.join(ROOT,"Install"))
import package_files
from Cores import os_toast
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
runloya=load_module("runloya_macos_under_test",os.path.join(ROOT,"RunLOYA.py"))
build_mac=load_module("build_macos_app_under_test",os.path.join(ROOT,"tools","build_macos_app.py"))
launcher=load_module("macos_launcher_under_test",os.path.join(ROOT,"Install","macos","loya_ng_launcher.py"))
def write(root,relative_path,text="x"):
    path=os.path.join(root,*relative_path.split("/"))
    os.makedirs(os.path.dirname(path),exist_ok=True)
    with open(path,"w",encoding="utf-8") as handle:handle.write(text)
    return path
class _Result:
    def __init__(self,returncode=0,stdout=""):
        self.returncode=returncode
        self.stdout=stdout
class MacToastTests(unittest.TestCase):
    def setUp(self):
        self.saved=(os_toast._is_macos,os_toast.subprocess,os_toast.shutil)
        os_toast._is_macos=lambda:True
    def tearDown(self):
        os_toast._is_macos,os_toast.subprocess,os_toast.shutil=self.saved
    def test_send_passes_text_as_arguments_not_script(self):
        calls=[]
        class Fake:
            def run(self,cmd,**kwargs):
                calls.append(cmd)
                return _Result(0)
        os_toast.subprocess=Fake()
        hostile='x" & do shell script "touch /tmp/pwn" & "'
        self.assertTrue(os_toast.send(hostile,"done"))
        cmd=calls[0]
        self.assertEqual(cmd[0],"osascript")
        script=" ".join(cmd[i+1] for i,part in enumerate(cmd) if part=="-e")
        self.assertNotIn("pwn",script)
        self.assertEqual(cmd[-3:],["LOYA NG","done",hostile])
    def test_available_needs_osascript(self):
        class Which:
            def __init__(self,found):self.found=found
            def which(self,name):return "/usr/bin/osascript" if self.found and name=="osascript" else None
        os_toast.shutil=Which(True)
        self.assertTrue(os_toast.available())
        os_toast.shutil=Which(False)
        self.assertFalse(os_toast.available())
class RunLoyaMacTests(unittest.TestCase):
    def setUp(self):
        self.saved=(runloya._is_macos,runloya._is_win)
        runloya._is_macos=lambda:True
        runloya._is_win=lambda:False
    def tearDown(self):
        runloya._is_macos,runloya._is_win=self.saved
    def test_linux_extra_is_dropped_on_macos(self):
        with tempfile.TemporaryDirectory() as folder:
            path=write(folder,"Requirements.json",json.dumps({"python":{"requires":">=3.10"},"pip":{"packages":[{"name":"pywebview","version":"==6.2.1","linux_extra":"gtk"}]}}))
            _req,packages=runloya._read_requirements(path)
        self.assertEqual(packages,["pywebview==6.2.1"])
    def test_runtime_help_names_cocoa_not_apt(self):
        text=runloya._webview_runtime_help("Traceback: boom")
        self.assertIn("Cocoa",text)
        self.assertNotIn("apt install",text)
        self.assertIn("boom",text)
    def test_runtime_check_uses_cocoa_probe(self):
        seen=[]
        saved=runloya._run
        runloya._run=lambda cmd,label:(seen.append(label),(0,""))[1]
        try:ok,_tail=runloya._check_webview_runtime("/usr/bin/python3")
        finally:runloya._run=saved
        self.assertTrue(ok)
        self.assertEqual(seen,["Verifying Cocoa WebKit runtime"])
class MacAppBuildTests(unittest.TestCase):
    def fake_release(self,root,version="4.0.1"):
        for relative_path in ("RunLOYA.py","LOYA_NG.py","Requirements.json","LICENSE","UI/windows/main.html","Assets/logox.png","Install/package_files.py","Install/macos/loya_ng_launcher.py","Install/macos/LOYA-NG-launcher.sh"):write(root,relative_path,relative_path)
        write(root,"Cores/Update/CurrentVersion.info",version)
        for relative_path in (".venv_macos/bin/python3",".venv_linux/bin/python3",".iconbuild/x.png","LOYA.app/Contents/Info.plist","Run LOYA.command","Data/settings.json",".DS_Store","UI/.DS_Store"):write(root,relative_path)
    def test_shipped_files_leave_out_mac_leftovers(self):
        with tempfile.TemporaryDirectory() as source:
            self.fake_release(source)
            files=build_mac.mac_shipped_files(source)
        self.assertIn("Install/macos/loya_ng_launcher.py",files)
        for relative_path in files:
            self.assertFalse(relative_path.startswith((".venv",".iconbuild","LOYA.app","Data/")),relative_path)
            self.assertNotIn(".DS_Store",relative_path)
            self.assertFalse(relative_path.endswith(".command"),relative_path)
    def test_stage_lays_out_bundle(self):
        with tempfile.TemporaryDirectory() as source,tempfile.TemporaryDirectory() as output:
            self.fake_release(source)
            app=os.path.join(output,"LOYA NG.app")
            info=build_mac.stage(source,app,icon=False)
            contents=os.path.join(app,"Contents")
            with open(os.path.join(contents,"Info.plist"),"rb") as handle:plist=plistlib.load(handle)
            self.assertEqual(plist["CFBundleExecutable"],"LOYA NG")
            self.assertEqual(plist["CFBundleShortVersionString"],"4.0.1")
            self.assertTrue(os.access(os.path.join(contents,"MacOS","LOYA NG"),os.X_OK))
            package=package_files.read_json(os.path.join(contents,"Resources","loya",package_files.PACKAGE_NAME))
            self.assertEqual(package["version"],"4.0.1")
            self.assertEqual(len(package["files"]),info["files"])
            leftovers=[name for current,dirs,names in os.walk(app) for name in names if name==".DS_Store"]
            self.assertEqual(leftovers,[])
class IconMetadataTests(unittest.TestCase):
    def chunk(self,kind,body):
        import struct,zlib
        return struct.pack(">I",len(body))+kind+body+struct.pack(">I",zlib.crc32(kind+body)&0xffffffff)
    def test_strip_keeps_pixels_and_drops_exif_text_and_provenance(self):
        import struct,zlib
        header=self.chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,6,0,0,0))
        pixels=self.chunk(b"IDAT",zlib.compress(b"\x00\x00\x00\x00\x00"))
        png=build_mac.PNG_SIGNATURE+header+self.chunk(b"eXIf",b"MM\x00*camera")+self.chunk(b"tEXt",b"Author\x00someone")+self.chunk(b"caBX",b"c2pa")+self.chunk(b"sRGB",b"\x00")+pixels+self.chunk(b"IEND",b"")
        with tempfile.TemporaryDirectory() as folder:
            path=os.path.join(folder,"icon.png")
            with open(path,"wb") as handle:handle.write(png)
            dropped=build_mac.strip_png_metadata(path)
            with open(path,"rb") as handle:clean=handle.read()
        self.assertEqual(sorted(dropped),["caBX","eXIf","tEXt"])
        for marker in (b"eXIf",b"tEXt",b"caBX",b"camera",b"someone"):self.assertNotIn(marker,clean)
        self.assertEqual(clean,build_mac.PNG_SIGNATURE+header+self.chunk(b"sRGB",b"\x00")+pixels+self.chunk(b"IEND",b""))
class MacLauncherTests(unittest.TestCase):
    def test_user_root_is_application_support(self):
        saved=os.environ.pop("LOYA_USER_ROOT",None)
        try:root=launcher.user_root()
        finally:
            if saved is not None:os.environ["LOYA_USER_ROOT"]=saved
        self.assertTrue(root.endswith(os.path.join("Library","Application Support","LOYA NG")))
    def test_prepare_syncs_payload_and_keeps_data(self):
        with tempfile.TemporaryDirectory() as package,tempfile.TemporaryDirectory() as target:
            write(package,"RunLOYA.py","new")
            write(package,"Cores/Update/CurrentVersion.info","4.0.1")
            package_files.write_json(os.path.join(package,package_files.PACKAGE_NAME),{"version":"4.0.1","stamp":"4.0.1-a","files":["RunLOYA.py","Cores/Update/CurrentVersion.info"]})
            write(target,"Data/settings.json","keep")
            result=launcher.prepare(package,target)
            self.assertTrue(result["synced"])
            self.assertTrue(result["first"])
            with open(os.path.join(target,"RunLOYA.py"),encoding="utf-8") as handle:self.assertEqual(handle.read(),"new")
            with open(os.path.join(target,"Data","settings.json"),encoding="utf-8") as handle:self.assertEqual(handle.read(),"keep")
            self.assertFalse(launcher.prepare(package,target)["synced"])
if __name__=="__main__":unittest.main()
