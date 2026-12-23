import configparser
import importlib.machinery
import importlib.util
import json,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
 loader=importlib.machinery.SourceFileLoader(name,str(path));spec=importlib.util.spec_from_loader(name,loader)
 module=importlib.util.module_from_spec(spec);loader.exec_module(module);return module

class RefinementTests(unittest.TestCase):
 def test_lua_dispatch_and_strict_address(self):
  module=load('lua_logout_fixture',ROOT/'bin/multienv-logout')
  with patch.object(module,'run',return_value=subprocess.CompletedProcess([],0,'function\n','')):
   self.assertTrue(module.lua_dispatch_available())
  self.assertEqual(module.close_command('0x123',True),['hyprctl','dispatch','hl.dsp.window.close({ window = "address:0x123" })'])
  self.assertEqual(module.close_command('0x123',False),['hyprctl','dispatch','closewindow','address:0x123'])
  for value in ['0x123.*','0x123")','.*','']:
   with self.assertRaises(ValueError):module.close_command(value,True)

 def test_lua_logout_closes_then_exits_without_uwsm(self):
  module=load('lua_logout_flow',ROOT/'bin/multienv-logout')
  def response(command,**kwargs):
   return subprocess.CompletedProcess(command,0,'function\n' if command[1]=='repl' else 'ok','')
  with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,{'HYPRLAND_INSTANCE_SIGNATURE':'fixture','XDG_RUNTIME_DIR':folder,'MULTIENV_ACTIVE_ENV':''}), patch('sys.argv',['multienv-logout']), patch.object(module,'clients',side_effect=[[{'address':'0x123'}],[]]), patch.object(module,'run',side_effect=response) as calls, patch('shutil.which',return_value=None):
   self.assertEqual(module.main(),0)
   self.assertIn(module.close_command('0x123',True),[c.args[0] for c in calls.call_args_list])
   self.assertIn(['hyprctl','dispatch','hl.dsp.exit()'],[c.args[0] for c in calls.call_args_list])

 def test_logout_uses_selected_launcher_envelope(self):
  module=load('logout_envelope_fixture',ROOT/'bin/multienv-logout')
  def response(command,**kwargs):
   if command==['hyprctl','clients','-j']: return subprocess.CompletedProcess(command,0,'[]','')
   if command[0]=='systemctl': return subprocess.CompletedProcess(command,0,'123\n','')
   if command==['hyprctl','instances','-j']: return subprocess.CompletedProcess(command,0,json.dumps([{'pid':456,'instance':'fixture'}]),'')
   return subprocess.CompletedProcess(command,0,'','')
  with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,{'HYPRLAND_INSTANCE_SIGNATURE':'fixture','XDG_RUNTIME_DIR':folder,'MULTIENV_ACTIVE_ENV':''}), patch('sys.argv',['multienv-logout']), patch.object(module,'run',side_effect=response) as calls, patch.object(module,'ancestor_pids',return_value={'456','123'}), patch('shutil.which',return_value='/usr/bin/uwsm'):
   self.assertEqual(module.main(),0)
   self.assertIn(['uwsm','stop'],[c.args[0] for c in calls.call_args_list])
   self.assertNotIn(['hyprctl','dispatch','exit'],[c.args[0] for c in calls.call_args_list])

 def test_theme_selects_qt6_greeter(self):
  metadata=configparser.ConfigParser()
  metadata.read(ROOT/'sddm/themes/multienv-selector/metadata.desktop')
  # SDDM defaults to its Qt 5 binary without this field, then falls back.
  self.assertEqual(metadata['SddmGreeterTheme'].get('QtVersion'),'6')
  self.assertEqual(metadata['SddmGreeterTheme'].get('MainScript'),'Main.qml')

 def test_greeter_switch_does_not_change_autologin(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);config=root/'config/multienv';config.mkdir(parents=True)
   autologin=root/'autologin.conf';autologin.write_text('[Autologin]\nUser=sample\nSession=sample.desktop\n')
   (config/'multienv.toml').write_text('[general]\nsddm_autologin_path='+json.dumps(str(autologin))+'\n')
   env=dict(os.environ,HOME=folder,XDG_CONFIG_HOME=str(root/'config'),MULTIENV_CONFIG=str(config/'multienv.toml'))
   result=subprocess.run([ROOT/'bin/multienv-logout','--greeter','--dry-run'],env=env,capture_output=True)
   self.assertEqual(result.returncode,3)
   self.assertIn('User=sample',autologin.read_text())

 def test_installer_owns_only_recorded_unchanged_files(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);prefix=root/'prefix';binary=prefix/'bin/multienv';binary.parent.mkdir(parents=True);binary.write_text('preexisting')
   env=dict(os.environ,HOME=folder,XDG_CONFIG_HOME=str(root/'config'))
   installer=ROOT/'bin/multienv-install'
   for _ in range(2): subprocess.run([installer,'--prefix',str(prefix)],env=env,check=True,capture_output=True)
   config=root/'config/multienv/multienv.toml';config.write_text('user customization')
   subprocess.run([installer,'--prefix',str(prefix),'--uninstall'],env=env,check=True,capture_output=True)
   self.assertEqual(binary.read_text(),'preexisting')
   self.assertEqual(config.read_text(),'user customization')

 def test_logout_preserves_unsaved_windows(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);binary=root/'bin';binary.mkdir();log=root/'commands'
   stub=binary/'hyprctl'
   stub.write_text('#!/usr/bin/env python3\nimport json,sys,os\nfrom pathlib import Path\nwith Path(os.environ["TEST_LOG"]).open("a") as f: f.write(" ".join(sys.argv[1:])+"\\n")\nif sys.argv[1:]==["clients","-j"]: print(json.dumps([{"address":"0x123"}]))\n')
   stub.chmod(0o755)
   notify=binary/'notify-send';notify.write_text('#!/bin/sh\nexit 0\n');notify.chmod(0o755)
   env=dict(os.environ,PATH=str(binary)+':'+os.environ['PATH'],HYPRLAND_INSTANCE_SIGNATURE='fixture',XDG_RUNTIME_DIR=folder,TEST_LOG=str(log))
   result=subprocess.run([ROOT/'bin/multienv-logout','--timeout','0'],env=env,capture_output=True)
   self.assertEqual(result.returncode,2)
   self.assertNotIn('dispatch exit',log.read_text())

 def test_session_paths_are_data_and_launch_failure_survives(self):
  with tempfile.TemporaryDirectory(prefix="multienv's space ") as folder:
   root=Path(folder);binary=root/'bin';binary.mkdir();config=root/'profile.conf';config.touch()
   stub=binary/'Hyprland';stub.write_text('#!/usr/bin/env python3\nimport sys,os,json\nfrom pathlib import Path\nPath(os.environ["TEST_ARGS"]).write_text(json.dumps(sys.argv[1:]))\nsys.exit(7)\n');stub.chmod(0o755)
   toml=root/'profile.toml';toml.write_text('[general]\nsession_manager="direct"\n[environments.test]\ncompositor="Hyprland"\nconfig_path='+json.dumps(str(config))+'\n')
   env=dict(os.environ,PATH=str(binary)+':'+os.environ['PATH'],TEST_ARGS=str(root/'args'))
   result=subprocess.run([ROOT/'bin/multienv-session','--config',str(toml),'test'],env=env,capture_output=True)
   self.assertEqual(result.returncode,7)
   self.assertEqual(json.loads((root/'args').read_text()),['--config',str(config)])

 def test_autologin_transaction_and_failed_validation(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);module=load('multienv_fixture',ROOT/'bin/multienv')
   target=root/'autologin.conf';target.write_text('original\n')
   module.write_atomic(target,'replacement\n')
   self.assertEqual(target.read_text(),'replacement\n')
   self.assertEqual(next(root.glob('autologin.conf.bak-*')).read_text(),'original\n')
   for name in ['../bad.desktop','/tmp/bad.desktop','x.desktop\nUser=bad']:
    with self.assertRaises(ValueError):module.session_filename(name)
   config=root/'invalid.conf';config.write_text('invalid_property = nonsense\n')
   issues=module.validate_environment('fixture',{'config_path':str(config),'session_desktop':'missing.desktop'}, {'general':{'wayland_sessions_dir':folder}})
   self.assertTrue(issues)

 def test_installer_customization_flags_and_plymouth_renderer(self):
  installer=load('multienv_install_files',ROOT/'bin/multienv-install-files')
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);logo=root/'custom.svg'
   logo.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="{ACCENT}"/></svg>')
   ns=type('Args',(),dict(brand='STUDIO',brand_tagline='CUSTOM WORKSTATION',brand_logo=str(logo),brand_logo_path='',brand_logo_colorize=True,motion_preset='zenith',motion_intensity='expressive',reduced_motion=True,session_aliases='Hyprland=Desktop'))()
   conf=installer.render_theme_conf((ROOT/'sddm/themes/multienv-selector/theme.conf').read_text(),ns).decode()
   self.assertIn('Brand=STUDIO',conf)
   self.assertIn('BrandTagline=CUSTOM WORKSTATION',conf)
   self.assertIn('BrandLogo=icons/brand-logo.svg',conf)
   self.assertIn('BrandLogoColorize=true',conf)
   self.assertIn('MotionPreset=zenith',conf)
   self.assertIn('ReducedMotion=true',conf)
   dry=subprocess.run([ROOT/'bin/multienv-install','--user','--theme','--plymouth','--activate-theme','--brand','STUDIO','--brand-logo',str(logo),'--dry-run'],env=dict(os.environ,HOME=folder),capture_output=True,text=True,check=True)
   self.assertIn('/usr/share/sddm/themes/multienv-selector/icons/brand-logo.svg',dry.stdout)
   self.assertIn('/usr/share/plymouth/themes/multienv-monolith/multienv-monolith.plymouth',dry.stdout)
   self.assertIn('/etc/sddm.conf.d/10-multienv-theme.conf',dry.stdout)
   guards=subprocess.run([ROOT/'bin/multienv-install','--user','--theme','--plymouth','--wayland-greeter','--protect-updates','--dry-run'],env=dict(os.environ,HOME=folder),capture_output=True,text=True,check=True)
   for expected in ('/usr/local/share/multienv/sddm-hyprland.lua','/etc/sddm.conf.d/99-zz-multienv-wayland.conf','/etc/mkinitcpio.conf.d/zz-multienv-plymouth.conf','/etc/pacman.d/hooks/85-multienv-login-restore.hook'):
    self.assertIn(expected,guards.stdout)
   panel_qml=(ROOT/'sddm/themes/multienv-selector/SecurePanel.qml').read_text(encoding='utf-8')
   self.assertIn('Screen.devicePixelRatio',panel_qml)
   self.assertIn('function px(v)',panel_qml)
   hook_text=(ROOT/'plymouth/multienv-monolith/85-multienv-login-restore.hook').read_text(encoding='utf-8')
   self.assertIn('When = PostTransaction',hook_text)
   self.assertIn('--no-initramfs --restore-guards',hook_text)
   self.assertIn('omarchy-boot-systemd',hook_text)
   sync_sh=(ROOT/'bin/multienv-plymouth-sync').read_text(encoding='utf-8')
   self.assertIn('omarchy-boot-rebuild',sync_sh)
   self.assertIn('/etc/mkinitcpio.d/*.preset',sync_sh)
   self.assertIn('tmp_blur=',sync_sh)
   ws_hook=ROOT/'plymouth/multienv-monolith/25-multienv-wallpaper-sync.sh'
   pu_hook=ROOT/'plymouth/multienv-monolith/25-multienv-post-update-guard.sh'
   for script in (ws_hook,pu_hook):
    subprocess.run(['bash','-n',str(script)],check=True)
   self.assertIn('setsid -f',ws_hook.read_text(encoding='utf-8'))
   self.assertIn('Boot Sync Failed',ws_hook.read_text(encoding='utf-8'))
   self.assertIn('--restore-guards',pu_hook.read_text(encoding='utf-8'))
   out_ply=root/'plymouth_out'
   subprocess.run(['python3',str(ROOT/'plymouth/multienv-monolith/render_assets.py'),'--out-dir',str(out_ply),'--brand','STUDIO'],check=True)
   for name in ('logo.png','card.png','entry.png','lock.png','bullet.png','progress_box.png','progress_bar.png','pulse_pill.png','multienv-monolith.script'):
    self.assertTrue((out_ply/name).is_file(),f'missing {name}')
   self.assertIn('S T U D I O', (out_ply/'multienv-monolith.script').read_text())

if __name__=="__main__": unittest.main(verbosity=2)
