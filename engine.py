import hashlib, html, ipaddress, json, math, os, re, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import av
from PIL import Image
from report import write_report


class Cancelled(Exception):
    pass


def seconds(value):
    if not value.strip():
        return None
    if not re.fullmatch(r'(?:\d+:){0,2}\d+(?:[.,]\d+)?', value.strip()):
        raise ValueError('Use seconds, MM:SS or HH:MM:SS (decimals allowed).')
    parts = list(map(float, value.replace(',', '.').split(':')))
    if any(v >= 60 for v in parts[1:]) or not all(map(math.isfinite, parts)):
        raise ValueError('Minutes and seconds after a colon must be below 60.')
    return sum(v * 60**i for i, v in enumerate(reversed(parts)))


def tools_dir():
    local_app_data = os.environ.get('LOCALAPPDATA')
    base = Path(local_app_data) if local_app_data else (Path.home() / '.videotoai')
    return base / 'VideoToAI' / 'bin'


def executable(name):
    found = shutil.which(name)
    if found:
        return found
    managed = tools_dir() / f'{name}.exe'
    if managed.is_file():
        return str(managed)
    local_app_data = os.environ.get('LOCALAPPDATA')
    if not local_app_data:
        return None
    root = Path(local_app_data) / 'Microsoft/WinGet/Packages'
    if not root.is_dir():
        return None
    return next(root.glob(('**/ffmpeg.exe' if name == 'ffmpeg' else 'yt-dlp.yt-dlp_*/yt-dlp.exe')), None)


def missing_tools():
    return [name for name in ('yt-dlp', 'ffmpeg') if not executable(name)]


_TOOL_SOURCES = {
    'yt-dlp': {
        'url': 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe',
        'checksum_url': 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/SHA2-256SUMS',
        'checksum_target': 'yt-dlp.exe',
        'license': 'The Unlicense',
    },
    'ffmpeg': {
        'url': 'https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/ffmpeg-master-latest-win64-gpl.zip',
        'checksum_url': 'https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/checksums.sha256',
        'checksum_target': 'ffmpeg-master-latest-win64-gpl.zip',
        'license': 'GPL-3.0',
    },
}


def _fetch_expected_sha256(checksum_url, target_name):
    req = Request(checksum_url, headers={'User-Agent': 'VideoToAI'})
    with urlopen(req, timeout=30) as resp:
        text = resp.read().decode('utf-8', errors='replace')
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[-1].lstrip('*') == target_name:
            digest = parts[0].lower()
            if re.fullmatch(r'[0-9a-f]{64}', digest):
                return digest
    raise RuntimeError(f'Could not find SHA-256 checksum for {target_name}.')


def install_tool(name, progress=None, cancel=None):
    spec = _TOOL_SOURCES[name]
    dest_dir = tools_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    if progress:
        progress(f'Fetching {name} checksum…', 0.05)
    expected = _fetch_expected_sha256(spec['checksum_url'], spec['checksum_target'])
    with tempfile.TemporaryDirectory(prefix=f'VideoToAI-{name}-') as tmp:
        tmp_file = Path(tmp) / spec['checksum_target']
        req = Request(spec['url'], headers={'User-Agent': 'VideoToAI'})
        hasher = hashlib.sha256()
        with urlopen(req, timeout=60) as resp, tmp_file.open('wb') as out:
            total = int(resp.headers.get('Content-Length') or 0)
            done = 0
            while True:
                if cancel and cancel.is_set():
                    raise Cancelled()
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                hasher.update(chunk)
                done += len(chunk)
                if progress:
                    frac = 0.1 + (0.75 * done / total) if total > 0 else 0.5
                    progress(f'Downloading {name}…', min(0.85, frac))
        if hasher.hexdigest().lower() != expected:
            raise RuntimeError(f'SHA-256 verification failed for {name}.')
        if progress:
            progress(f'Installing {name}…', 0.92)
        if name == 'yt-dlp':
            shutil.move(str(tmp_file), str(dest_dir / 'yt-dlp.exe'))
        else:
            with zipfile.ZipFile(tmp_file) as zf:
                exe_member = next((m for m in zf.namelist() if m.lower().endswith('/bin/ffmpeg.exe')), None)
                if not exe_member:
                    raise RuntimeError('ffmpeg.exe was not found in the downloaded archive.')
                with zf.open(exe_member) as src, (dest_dir / 'ffmpeg.exe').open('wb') as dst:
                    shutil.copyfileobj(src, dst)
                lic_member = next((m for m in zf.namelist() if m.lower().endswith('/license.txt')), None)
                if lic_member:
                    with zf.open(lic_member) as src, (dest_dir / 'FFMPEG-LICENSE.txt').open('wb') as dst:
                        shutil.copyfileobj(src, dst)
    if progress:
        progress(f'{name} installed', 1.0)


def _validate_public_url(url):
    parsed = urlsplit(url)
    host = (parsed.hostname or '').strip().lower()
    if not host:
        raise ValueError('Enter a complete public URL.')
    if host in {'localhost', 'localhost.localdomain'} or host.endswith('.local'):
        raise ValueError('Local or private network URLs are not supported.')
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        raise ValueError('Local or private network URLs are not supported.')


def run(args, folder, tick):
    log = folder / 'process.log'
    with log.open('wb') as out:
        with subprocess.Popen(args, cwd=folder, stdin=subprocess.DEVNULL, stdout=out,
                              stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW) as p:
            try:
                while p.poll() is None:
                    tick()
                    time.sleep(.2)
            finally:
                if p.poll() is None:
                    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'],
                                   creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
                    if p.poll() is None:
                        p.kill()
    if p.returncode:
        raise RuntimeError(log.read_text('utf8', errors='replace')[-900:].strip() or 'Media processing failed.')


def download(url, folder, update):
    exe = executable('yt-dlp')
    if not exe:
        raise RuntimeError('Cannot find yt-dlp. Check your installation and PATH.')
    base = [exe, '--ignore-config', '--no-playlist', '--no-cache-dir', '--newline',
            '--encoding', 'utf-8', '--socket-timeout', '20', '--retries', '2']
    ff = executable('ffmpeg')
    if ff:
        base += ['--ffmpeg-location', ff]
    update('Reading public video information…', .01)
    run(base + ['--no-warnings', '-J', '--', url], folder, lambda: update('Reading video information…', .01))
    raw = (folder/'process.log').read_text('utf8')
    info = next((json.loads(line) for line in raw.splitlines() if line.startswith('{')), None)
    if not info:
        raise RuntimeError('yt-dlp returned no metadata for this video.')
    if info.get('is_live') or info.get('_type') == 'playlist':
        raise ValueError('Choose a single recorded video.')
    def tick():
        with (folder/'process.log').open('rb') as log:
            log.seek(max(0, os.fstat(log.fileno()).st_size-2048))
            matches = re.findall(rb'(\d+(?:\.\d+)?)%', log.read())
        percent = float(matches[-1]) if matches else 0
        update(f'Downloading video · {percent:g}%', .03 + .002*percent)
    run(base + ['-f', 'bv*[height<=1080]+ba/b[height<=1080]/b/bv*+ba/bv*',
                '-o', 'media.%(ext)s', '--', url], folder, tick)
    path = next((item for item in folder.glob('media.*') if item.suffix not in ('.part','.ytdl')), None)
    if not path:
        raise RuntimeError('yt-dlp could not save a video. Check that the URL is public and playable.')
    for key, flag in [('subtitles', '--write-subs'), ('automatic_captions', '--write-auto-subs')]:
        langs = [k for k,v in (info.get(key) or {}).items() if k != 'live_chat' and v]
        if not langs:
            continue
        preferred = ['en', 'en-orig', info.get('language'), 'en-US', 'en-GB']
        lang = next((k for k in preferred if k in langs), langs[0])
        try:
            run(base + ['--skip-download', flag, '--sub-langs', re.escape(lang),
                        '--sub-format', 'vtt/srt/ass/best', '-o', 'media.%(ext)s', '--', url],
                folder, lambda: update('Fetching captions…', .24))
            if any(p.suffix in SUBS for p in folder.glob('media.*')):
                break
        except RuntimeError:
            continue
    return path, info.get('title') or 'Video'


SUBS = {'.vtt', '.srt', '.ass', '.ssa', '.webvtt'}


def clean(text):
    return ' '.join(html.unescape(re.sub(r'<[^>]*>|\{\\[^}]*\}', '', text.replace(r'\N',' '))).split())


def captions(path, start, stop, check):
    nearby = [p for p in path.parent.iterdir() if p.suffix.lower() in SUBS and
              p.name.lower().startswith(path.stem.lower()+'.')]
    nearby.sort(key=lambda p: (p.stem != path.stem, '.en.' not in p.name.lower(), p.name))
    for item in nearby+[path]:
        check()
        try:
            with av.open(str(item)) as media:
                origin = (media.start_time or 0)/av.time_base if item == path else 0
                tracks = [s.index for s in media.streams.subtitles]
        except (av.error.FFmpegError, OSError):
            continue
        for idx in tracks:
            rows = []
            try:
                with av.open(str(item)) as media:
                    for packet in media.demux(media.streams[idx]):
                        check()
                        if packet.pts is None:
                            continue
                        a = float(packet.pts*packet.time_base)-origin
                        b = a + (float(packet.duration*packet.time_base) if packet.duration else 2)
                        if a >= stop:
                            break
                        if b <= start:
                            continue
                        for sub in packet.decode():
                            raw = getattr(sub, 'dialogue', b'') or getattr(sub, 'text', b'')
                            line = clean(raw.decode('utf8','replace') if isinstance(raw,bytes) else raw)
                            if line:
                                if rows and rows[-1][2] == line and rows[-1][1] >= a-.05:
                                    rows[-1] = (rows[-1][0], min(stop,b), line)
                                else:
                                    rows.append((max(start,a), min(stop,b), line))
            except (av.error.FFmpegError, OSError, ValueError):
                continue
            if rows:
                return sorted(rows), 'Embedded subtitles' if item == path else 'Subtitles · '+item.name
    return [], ''

def extract(path, folder, start, stop, interval, count, update, check):
    frames = []
    with av.open(str(path)) as media:
        stream = media.streams.video[0]
        stream.thread_type = 'AUTO'
        origin = (media.start_time or 0)/av.time_base
        if start:
            try:
                media.seek(int((start+origin)*av.time_base))
            except av.error.FFmpegError:
                pass
        previous = None

        def save(frame, target):
            image = frame.to_image()
            rotation = getattr(frame, 'rotation', 0)
            if rotation:
                image = image.rotate(rotation, expand=True)
            image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            dest = folder/f'{len(frames):08}.jpg'
            image.save(dest, quality=90, subsampling=0)
            frames.append((target,dest))
            update(f'Frame {len(frames):,} of {count:,}', .50+.35*len(frames)/count)

        for frame in media.decode(stream):
            check()
            if frame.time is None:
                continue
            t = frame.time-origin
            while len(frames)<count:
                target = start + len(frames)*interval
                if t < target - .000001:
                    break
                save(previous if previous is not None and t > target+.000001 else frame, target)
            previous = frame
            if len(frames) == count:
                break
        if previous is not None and len(frames)<count:
            target = start + len(frames)*interval
            if target < previous.time-origin+float(previous.duration or 1)*float(stream.time_base)+.001:
                save(previous, target)
    if not frames:
        raise ValueError('No readable video frames in this range. Check the start time.')
    return frames


def speech(path, folder, start, stop, update):
    ff = executable('ffmpeg')
    audio = folder/'speech.wav'
    if ff:
        run([ff,'-nostdin','-v','error','-ss',str(start),'-i',path,'-t',str(stop-start),
             '-vn','-ac','1','-ar','16000',audio], folder, lambda: update('Preparing mono audio…',.28))
    else:
        audio = path
    result = folder/'speech.jsonl'
    def tick():
        try:
            fraction = float((folder/'position').read_text())
        except (ValueError,OSError):
            fraction = 0
        update('Transcribing locally…' if fraction else 'Loading Whisper Small · first use downloads model weights…',
               .30+.19*fraction)
    try:
        worker_cmd = (
            [sys.executable, '--speech-worker']
            if getattr(sys, 'frozen', False)
            else [sys.executable, Path(__file__).with_name('speech.py').resolve()]
        )
        run(worker_cmd + [audio, str(0 if ff else start), str(stop-start)], folder, tick)
    except RuntimeError as e:
        raise RuntimeError('Local Whisper transcription failed. First use needs internet access to download Small. '
                           'You can also place a matching .srt file beside the video.\n'+str(e)) from e
    return [(start+a,min(stop,start+b),line) for a,b,line in
            map(json.loads,result.read_text('utf8').splitlines()) if a<stop-start and line]


def process(source, output, mode, start, end, progress, confirm, cancel):
    def check():
        if cancel.is_set():
            raise Cancelled()
    last = [0]
    def update(message, fraction):
        check()
        now = time.monotonic()
        if now-last[0] > .08 or fraction >= 1:
            progress(message,fraction)
            last[0] = now
    begin, finish = seconds(start) or 0, seconds(end)
    if finish is not None and finish <= begin:
        raise ValueError('End must be later than start.')
    interval = {'Quick':5,'Standard':2,'Detailed':.5}[mode]
    output = Path(output).expanduser().resolve()
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='VideoToAI-') as temp:
        folder = Path(temp)
        source = source.strip().strip('"')
        if source.lower().startswith(('http://','https://')):
            _validate_public_url(source)
            path,title = download(source,folder,update)
        else:
            path = Path(source).expanduser().resolve()
            if not path.is_file():
                raise ValueError('Choose an existing video file or enter a public HTTP(S) URL.')
            title = path.stem
        update('Checking video duration…',.25)
        with av.open(str(path)) as media:
            if not media.streams.video:
                raise ValueError('This file contains no video track.')
            video = media.streams.video[0]
            duration = float(video.duration*video.time_base) if video.duration else (media.duration or 0)/av.time_base
            audio = bool(media.streams.audio)
        if duration <= 0 and finish is None:
            raise ValueError('Unknown video duration. Specify an end time.')
        stop = min(finish or duration,duration) if duration>0 else finish
        if begin >= stop:
            raise ValueError(f'Start must be before the video ends ({duration:.2f} seconds).')
        count = math.ceil((stop-begin)/interval)
        if count >= 200 and not confirm(f'This clip will create about {count:,} images and at least '
            f'{(count+1)//2:,} frame pages. The PDF may use hundreds of MB or more and require '
            'substantial memory. Choose Quick or a shorter clip to reduce size.\n\nContinue?'):
            raise Cancelled()
        update('Looking for subtitles…',.26)
        rows,label = captions(path,begin,stop,check)
        if not rows and audio:
            rows = speech(path,folder,begin,stop,update)
            label = 'Faster Whisper Small · CPU INT8'
        frames = extract(path,folder,begin,stop,interval,count,update,check)
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_',title)[:80].strip(' .') or 'Video'
        with tempfile.TemporaryDirectory(dir=output,prefix='.video-report-') as staging:
            pdf,txt = [Path(staging)/('report.'+ext) for ext in ('pdf','txt')]
            write_report(pdf,txt,title,frames,rows,label or 'No audio or captions',
                         lambda msg,f: update(msg,.85+.14*f))
            check()
            index = 1
            while True:
                stem = name+' - '+mode+(f' ({index})' if index>1 else '')
                dest,transcript = [output/(stem+'.'+ext) for ext in ('pdf','txt')]
                if not dest.exists() and not transcript.exists():
                    break
                index += 1
            pdf.rename(dest)
            try:
                txt.rename(transcript)
            except Exception:
                dest.unlink(missing_ok=True)
                raise
    progress('Complete',1)
    return dest,transcript
