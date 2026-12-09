"""Read named regular files from our clean, offline GPT/ext4 guest via qemu-nbd."""
import os, socket, struct, subprocess, sys, tempfile, time
from pathlib import Path
from functools import lru_cache

def u16(b,i): return struct.unpack_from('<H',b,i)[0]
def u32(b,i): return struct.unpack_from('<I',b,i)[0]
def u64(b,i): return struct.unpack_from('<Q',b,i)[0]

image=Path(sys.argv[1]).resolve(); destination=Path(sys.argv[2]).resolve()
destination.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
 path=Path(tmp)/'nbd.sock'
 proc=subprocess.Popen(['qemu-nbd','--read-only','--format=qcow2','--socket',str(path),str(image)])
 try:
  for i in range(500):
   if path.exists():break
   if proc.poll() is not None:raise RuntimeError('qemu-nbd failed')
   time.sleep(.01)
  with socket.socket(socket.AF_UNIX) as s:
   s.settimeout(15);s.connect(str(path)); f=s.makefile('rb')
   assert f.read(16)==b'NBDMAGICIHAVEOPT'
   serverflags=struct.unpack('!H',f.read(2))[0]; assert serverflags&3==3
   s.sendall(struct.pack('!I',3)+b'IHAVEOPT'+struct.pack('!II',1,0))
   capacity,transmission=struct.unpack('!QH',f.read(10))
   def read(offset,length):
    assert 0<=offset<=capacity and 0<=length<=2**22 and offset+length<=capacity
    s.sendall(struct.pack('!IHHQQI',0x25609513,0,0,1,offset,length))
    magic,error,handle=struct.unpack('!IIQ',f.read(16))
    assert magic==0x67446698 and not error and handle==1
    data=f.read(length);assert len(data)==length;return data
   entry=read(1024,128)
   root=u64(entry,32)*512
   sb=read(root+1024,1024); assert u16(sb,56)==0xef53
   blocksize=1024<<u32(sb,24); isize=u16(sb,88); dsize=max(32,u16(sb,254))
   pergroup=u32(sb,40);gdt=root+(2 if blocksize==1024 else 1)*blocksize
   @lru_cache(maxsize=256)
   def block(n):return read(root+n*blocksize,blocksize)
   def inode(n):
    gn,idx=divmod(n-1,pergroup); gd=read(gdt+gn*dsize,dsize)
    table=u32(gd,8)+(u32(gd,40)<<32 if dsize>=64 else 0)
    return read(root+table*blocksize+idx*isize,isize)
   def extents(tree):
    assert u16(tree,0)==0xf30a
    count,depth=u16(tree,2),u16(tree,6)
    assert depth<=5 and count<=(len(tree)-12)//12
    for i in range(count):
     off=12+i*12
     if depth:
      yield from extents(block(u32(tree,off+4)+(u16(tree,off+8)<<32)))
     else:
      logical,n,hi,lo=struct.unpack_from('<IHHI',tree,off)
      assert 0<n<=32768
      yield logical,n,(hi<<32)+lo
   def content(n):
    nd=inode(n);size=u32(nd,4)+(u32(nd,108)<<32)
    assert size<8*1024*1024 and u32(nd,32)&0x80000
    result=bytearray(size)
    for logical,count,physical in extents(nd[40:100]):
     for i in range(count):
      pos=(logical+i)*blocksize
      if pos>=size:break
      length=min(size-pos,blocksize); result[pos:pos+length]=block(physical+i)[:length]
    return bytes(result)
   @lru_cache(maxsize=128)
   def directory(n):
    assert u16(inode(n),0)&0xf000==0x4000
    data=content(n);offset=0;names={}
    while offset<len(data):
     target,span,namelen,_=struct.unpack_from('<IHBB',data,offset)
     assert span>=8 and span<=len(data)-offset
     if target:names[data[offset+8:offset+8+namelen].decode()]=target
     offset+=span
    return names
   for name in sys.argv[3:]:
    n=2
    for part in Path(name).parts:
     if part!='/':n=directory(n)[part]
    assert u16(inode(n),0)&0xf000==0x8000
    out=destination/Path(name).name; data=content(n);out.write_bytes(data);print(name,len(data))
 finally:
  proc.terminate();proc.wait(timeout=10)
