import plistlib,sys,zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    plists=[p for p in z.namelist() if p.startswith('Payload/') and p.count('/')==2 and p.endswith('.app/Info.plist')]
    if len(plists)!=1: raise SystemExit('Ambiguous main bundle')
    info=plistlib.loads(z.read(plists[0]))
    if str(info['CFBundleVersion'])!='218' or info['CFBundleShortVersionString']!='13.5':
        raise SystemExit('Expected Build 218 Telegram 13.5')
    root=plists[0][:-len('Info.plist')]
    binary=z.read(root+'Frameworks/TelegramUIFramework.framework/TelegramUIFramework')
    for token in ('WinterPreviewController','WinterPreferences','Jerkgram.Ambient.PlaneChanged','JerkgramAmbientCoordinator','jerkgram.seasonalEffects.v1','Jerkgram/Settings/AboutPlane','WinterTrioView','PeerInfoScreenImpl','ProfileScreenComponent','WinterSnowDiagnostics','Интенсивность полёта'):
        if token.encode() not in binary: raise SystemExit('Missing personalization marker '+token)
    print('PASS 218 main version and TelegramUI binary markers')
