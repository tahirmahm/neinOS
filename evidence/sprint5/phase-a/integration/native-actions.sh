set -eu
source /workspace/work/phase-a-combined/env
cd "$fixture/frames"
point() {
    python3 - "$1" "$2" <<'PY'
from PIL import Image
import sys
im=Image.open(sys.argv[1]).convert('RGB'); rgb={'red':(255,96,89),'yellow':(255,189,48),'green':(41,201,65)}[sys.argv[2]]
xy=[(i%im.width,i//im.width) for i,col in enumerate(im.getdata()) if col==rgb]
print(sum(x for x,y in xy)//len(xy),sum(y for x,y in xy)//len(xy))
PY
}
click_light() { read -r px py < <(point "$1" "$2"); wlrctl pointer move -3000 -3000; wlrctl pointer move "$px" "$py"; sleep .12; wlrctl pointer click; sleep .4; }
click_light overlapping.png green
wlrctl toplevel find app_id:org.neinos.Searchlight state:fullscreen
grim fullscreen.png
click_light fullscreen.png green
! wlrctl toplevel find app_id:org.neinos.Searchlight state:fullscreen
grim restored.png
click_light restored.png yellow
wlrctl toplevel find app_id:org.neinos.Searchlight state:minimized
grim settings.png
wlrctl toplevel focus app_id:org.neinos.Searchlight
sleep .35
grim focused.png
click_light focused.png red
! wlrctl toplevel find app_id:org.neinos.Searchlight
echo 'Observed Searchlight fullscreen, restoration, minimisation and close via native pointer controls.'
