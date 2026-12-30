"""Build the self-contained LikeC4 component for both serve and build."""
import re
from pathlib import Path
from subprocess import run
from mkdocs.exceptions import PluginError


def on_post_build(config):
    root = Path(config.config_file_path).parent
    bundle = Path(config.site_dir) / 'assets/c4/views.js'
    bundle.parent.mkdir(parents=True, exist_ok=True)
    result = run(['likec4', 'gen', 'webcomponent', '--no-use-dot', 'architecture', '-o', str(bundle)],
                 cwd=root, check=False)
    if result.returncode or not bundle.is_file():
        raise PluginError('LikeC4 generation failed. Check architecture/whatamicraft.c4.')
    # LikeC4's web component embeds remote font-face rules. Keep the manual offline.
    js = bundle.read_text(encoding='utf-8')
    js = re.sub(r'url\(https://cdn\.jsdelivr\.net/fontsource/[^)]+\)format\("woff2-variations"\)',
                'local("Arial"),local("Liberation Sans")', js)
    bundle.write_text(js, encoding='utf-8')
