#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare a narrow KWin 6.3 trial port from the two pinned source trees."""

import json
import shutil
import subprocess
import sys
from pathlib import Path


STOCK = 'b8de4329447824b1b1e7a36b3a57acfd069f1423'
GLASS = 'a589608d036b3742b3cbae1632428419ededadb3'


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Unexpected upstream text: {old}')
    return text.replace(old, new, 1)


def modify(path, transform):
    path.write_text(transform(path.read_text()))


def prepare(stock, glass, output):
    if git(stock, 'rev-parse', 'HEAD').strip() != STOCK:
        raise ValueError('Use the pinned KWin 6.3.6 checkout')
    if git(stock, 'diff-index', 'HEAD', '--'):
        raise ValueError('Use a clean KWin checkout')
    if git(glass, 'rev-parse', f'{GLASS}^{{commit}}').strip() != GLASS:
        raise ValueError('Use the pinned KWin Effects Glass commit')
    donor = git(glass, 'show', f'{GLASS}:src/shaders/snells-glass.glsl')
    sample_start = donor.index('vec4 processSample(')
    sample_end = donor.index('\nGlassFragment snellsRefraction(')
    sample = donor[sample_start:sample_end].strip()

    shutil.copytree(stock / 'src/plugins/blur', output)
    (output / 'metadata.json').write_text(json.dumps({
        'KPlugin': {
            'Id': 'nein-kwin-glass', 'Name': 'neinOS compositor glass trial',
            'Description': 'An isolated KWin 6.3 blur and Snell sampling trial',
            'Category': 'Appearance', 'EnabledByDefault': False, 'License': 'GPL-3.0',
        },
    }, indent=2) + '\n')
    for filename in ('blur.cpp', 'blur.h', 'main.cpp', 'blurconfig.kcfgc'):
        modify(output / filename, lambda text: text.replace('BlurEffect', 'TrialGlassEffect')
               .replace('BlurConfig', 'TrialGlassConfig'))
    modify(output / 'main.cpp', lambda text: text.replace('"metadata.json.stripped"', '"metadata.json"'))
    modify(output / 'blur.qrc', lambda text: text.replace('/effects/blur/', '/effects/nein-trial/'))

    def update_cpp(text):
        text = text.replace(':/effects/blur/', ':/effects/nein-trial/')
        text = text.replace('Q_INIT_RESOURCE(blur)', 'Q_INIT_RESOURCE(nein_trial)')
        intermediate = '        for (size_t i = renderInfo.framebuffers.size() - 1; i > 1; --i) {'
        text = replace_once(text, intermediate,
                            '        m_upsamplePass.shader->setUniform("trialRefraction", 0);\n' + intermediate)
        final = '        // The last upsampling pass is rendered on the screen, not in framebuffers[0].'
        return replace_once(text, final, final + '''
        static const int refraction = qEnvironmentVariableIntValue("NEINOS_TRIAL_REFRACTION");
        m_upsamplePass.shader->setUniform("trialRefraction", refraction);
        m_upsamplePass.shader->setUniform("trialLensSize",
                                         QVector2D(deviceBackgroundRect.width(), deviceBackgroundRect.height()));''')

    modify(output / 'blur.cpp', update_cpp)
    adapter = (Path(__file__).parent / 'trial-refraction.glsl').read_text()
    origin = f'// processSample from 4v3ngR/kwin-effects-glass {GLASS}.\n'

    def update_shader(text, use_core):
        sample_code = sample if use_core else sample.replace('texture(', 'texture2D(')
        helpers = origin + sample_code + '\n\n' + adapter + '\n'
        body = 'void main(void)\n{\n'
        text = replace_once(text, body, helpers + body)
        target = '    fragColor = sum / 12.0;' if use_core else '    gl_FragColor = sum / 12.0;'
        branch = '''    if (trialRefraction != 0) {
        float weight;
        vec4 refracted = trialRefract(uv, weight);
        sum = mix(sum, refracted * 12.0, weight);
    }
'''
        return replace_once(text, target, branch + target)

    for filename, use_core in (('upsample.frag', False), ('upsample_core.frag', True)):
        modify(output / 'shaders' / filename, lambda text: update_shader(text, use_core))
    (output / 'COPYING.glass').write_text(git(glass, 'show', f'{GLASS}:LICENSE'))
    for filename in ('GPL-2.0-or-later.txt', 'GPL-3.0-or-later.txt'):
        source = stock / 'LICENSES' / filename
        if source.is_file():
            shutil.copyfile(source, output / filename)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('usage: prepare-port.py STOCK_WORKTREE PINNED_GLASS_REPOSITORY NEW_BUILD_SOURCE')
    prepare(*(Path(value).resolve() for value in sys.argv[1:]))
