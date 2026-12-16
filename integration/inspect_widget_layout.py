#!/usr/bin/env python3
"""Read the actual app's Swift reflection field descriptors (not device execution)."""
import struct,zipfile,sys,json
from pathlib import Path

NAMES={'WidgetExtensionConnector','WidgetExtensionConnection','MessageWidgetExtensionHost'}

def read_layout(ipa):
    with zipfile.ZipFile(ipa) as z:
        name,=[n for n in z.namelist() if n.endswith('/TelegramUIFramework')]
        b=z.read(name)
    assert b[:4]==b'\xcf\xfa\xed\xfe','expected arm64 Mach-O'
    segments=[];sections={};off=32
    for _ in range(struct.unpack_from('<I',b,16)[0]):
        command,length=struct.unpack_from('<II',b,off)
        if command==0x19:
            seg,vm,vsz,fo,fs=struct.unpack_from('<16s4Q',b,off+8)
            segments.append((vm,fs,fo))
            count=struct.unpack_from('<I',b,off+64)[0]
            for i in range(count):
                n,s,addr,size,offset=struct.unpack_from('<16s16sQQI',b,off+72+80*i)
                sections[(s.rstrip(b'\0'),n.rstrip(b'\0'))]=(addr,size,offset)
        off+=length
    def position(addr,length=1):
        for vm,size,fo in segments:
            if vm<=addr and addr+length<=vm+size:return fo+addr-vm
        raise ValueError(hex(addr))
    def read(addr,n):return b[position(addr,n):position(addr,n)+n]
    def c_string(addr):
        pos=position(addr);end=b.find(b'\0',pos,pos+4096)
        assert end>=0
        return b[pos:end]
    def rel(addr):
        v=struct.unpack('<i',read(addr,4))[0]
        return addr+v if v else None
    # Symbolic references in mangled type strings contain embedded NULs. Read
    # past their fixed-width payload rather than treating it as terminator.
    def type_name(addr):
        pos=position(addr);end=pos
        while end-pos<4096:
            c=b[end]
            if c==0:return b[pos:end]
            if 1<=c<=0x17:end+=5
            elif 0x18<=c<=0x1f:end+=9
            else:end+=1
        raise ValueError('unterminated type ref')
    addr,size,_=sections[(b'__TEXT',b'__swift5_types')]
    out={}
    for ref in range(addr,addr+size,4):
        try:
            desc=rel(ref)
            if not desc:continue
            flags=struct.unpack('<I',read(desc,4))[0]
            if flags&0x1f!=16:continue # class descriptor
            name=c_string(rel(desc+8)).decode()
            if name not in NAMES:continue
            field=rel(desc+16)
            assert field
            _,_,kind,record_size,count=struct.unpack('<iiHHI',read(field,16))
            assert record_size>=12 and count<100
            fields={}
            for i in range(count):
                row=field+16+i*record_size
                mangled=type_name(rel(row+4))
                nm=c_string(rel(row+8)).decode()
                fields[nm]={'mangled_type_hex':mangled.hex(),'plain':mangled.decode('ascii',errors='replace')}
            assert name not in out
            out[name]=fields
        except (ValueError,UnicodeError):
            continue
    assert set(out)==NAMES,sorted(out)
    return out

def gate(layout):
    connector=layout['WidgetExtensionConnector']; connection=layout['WidgetExtensionConnection']
    assert set(connector)=={'$defaultActor','launches','current','launching','identity','missing'},list(connector)
    assert connector['identity']['plain']=='ypSg','identity still requires non-Any metadata'
    assert set(connection)=={'sendRequest','closeSession','interruption','closed'},list(connection)
    assert connection['closeSession']['plain'] in ('yyc','yytc'),'unexpected close storage layout'
    return True

if __name__=='__main__':
    layout=read_layout(Path(sys.argv[1]))
    print(json.dumps(layout,indent=2))
    if '--gate' in sys.argv:
        gate(layout);print('PASS platform types absent from eager widget class stored layout')
