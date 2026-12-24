import os,subprocess,sys
sys.dont_write_bytecode=True
# The macOS counterpart of Install/linux/loya_ng_launcher.py. "LOYA NG.app" keeps a read-only copy of the program in
# Contents/Resources/loya. Every user gets a private copy in ~/Library/Application Support/LOYA NG on the first start
# (and after each app update), with Data, Logs and Backups beside it, then RunLOYA.py runs from there.
HERE=os.path.dirname(os.path.abspath(__file__))
PACKAGE_ROOT=os.environ.get("LOYA_PACKAGE_ROOT") or os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0,os.path.join(PACKAGE_ROOT,"Install"))
import package_files
VENV_NAME=".venv_linux"  # RunLOYA.py names its POSIX virtual environment .venv_linux on macOS too
def user_root():
    override=os.environ.get("LOYA_USER_ROOT")
    if override:return override
    return os.path.join(os.path.expanduser("~"),"Library","Application Support",package_files.APP_NAME)
def needs_sync(package,target):
    installed=package_files.read_json(os.path.join(target,package_files.MANIFEST_NAME))
    if not installed.get("files"):return True
    if installed.get("stamp")==package.get("stamp"):return False
    return package_files.version_tuple(package_files.read_version(target))<=package_files.version_tuple(package.get("version"))
def notify(message):
    # Message text goes in as an argument, not into the AppleScript source.
    script=["-e","on run argv","-e","display notification (item 2 of argv) with title (item 1 of argv)","-e","end run"]
    try:subprocess.Popen(["osascript"]+script+[package_files.APP_NAME,message],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError:pass
def prepare(package_root=PACKAGE_ROOT,target=None):
    target=target or user_root()
    package=package_files.read_json(os.path.join(package_root,package_files.PACKAGE_NAME))
    if not package.get("files"):raise RuntimeError("The "+package_files.APP_NAME+" files in "+package_root+" are incomplete. Download LOYA NG.app again.")
    if not needs_sync(package,target):return {"synced":False,"target":target}
    if package_files.app_running(target):
        print(package_files.APP_NAME+" is running, the update from the app bundle is applied at the next start.",file=sys.stderr)
        return {"synced":False,"target":target}
    first=not os.path.isdir(os.path.join(target,VENV_NAME))
    result=package_files.sync_tree(package_root,target,package["files"],{"version":package.get("version",""),"stamp":package.get("stamp",""),"platform":"macos-app","source":"LOYA NG.app"})
    result.update({"synced":True,"target":target,"first":first})
    return result
def main(argv):
    try:result=prepare()
    except (OSError,RuntimeError) as error:
        print("Error: %s"%error,file=sys.stderr)
        return 1
    if result.get("first"):notify("Setting up for the first start. This can take a few minutes.")
    os.chdir(result["target"])
    os.execv(sys.executable,[sys.executable,os.path.join(result["target"],"RunLOYA.py")]+list(argv))
if __name__=="__main__":raise SystemExit(main(sys.argv[1:]))
