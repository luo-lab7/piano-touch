"""Pack the offline player into one page, using only the Python standard library."""
import base64,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def text(path):return (ROOT/path).read_text(encoding='utf8')
def local_sound(path):
    file=(ROOT/path).resolve()
    assert file.is_relative_to((ROOT/'web/recordings').resolve())
    fmt={'.wav':'wav','.mp3':'mpeg'}[file.suffix]
    return 'data:audio/'+fmt+';base64,'+base64.b64encode(file.read_bytes()).decode('ascii')
def build():
    page=text('index.html')
    page=page.replace('<link href="web/style.css" rel="stylesheet">','<style>'+text('web/style.css')+'</style>')
    raw=text('web/data.js').strip()
    assert raw.startswith("window.TOUCH_DATA=") and raw.endswith(';')
    data=json.loads(raw.split('=',1)[1][:-1])
    for t in data['tracks']:t['audio']=local_sound(t['audio'])
    data['sample']=[local_sound(t)for t in data['sample']]
    inline=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    page=page.replace('<script src="web/data.js"></script>','<script>window.TOUCH_DATA='+inline+';</script>')
    page=page.replace('<script src="web/app.js"></script>','<script>'+text('web/app.js').replace('</script','<\\/script')+'</script>')
    assert 'src="web/'not in page and 'href="web/'not in page
    out=ROOT/'build/piano.html';out.parent.mkdir(exist_ok=True)
    out.write_text(page,encoding='utf8');print('Built build/piano.html')
if __name__=='__main__':build()
