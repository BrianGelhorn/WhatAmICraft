"""Compile a Standard episode from the checked plan."""
from functools import partial
from whatamicraft.engine.planning.difficulty import check
import whatamicraft.engine.quality.pacing_check as pc
from whatamicraft.engine.sound.quiz_audio import render_quiz_audio
from whatamicraft.engine.script.quiz_cues import build_cues, load_cached_voice
from whatamicraft.engine.visual.quiz_layers import compose_frame as quiz_frame


def compile_quiz(card, voice='auto', *, checkpoint=None, variation=None, reuse=None, take=0, epilogue=None, intro=None):
    """Production Edition 10: cognitive-paced Standard (4 Cairo layers + 116 BPM ASMR audio)."""
    checked = check(card)
    if checkpoint is not None:
        import json
        saved = json.loads((checkpoint/'plan.json').read_text())
        if saved['card'] != json.loads(json.dumps(checked)):
            raise ValueError('La ficha cambió desde el intento guardado.')
        voice_wav = checkpoint/'alex.wav' if saved['voiced'] else None
        if voice_wav and not voice_wav.is_file():
            raise ValueError('Falta la toma de Alex del intento.')
        cues = saved['cues']
    else:
        voice_wav, voice_cues = (None, None) if voice == 'off' else load_cached_voice(checked['id'])
        cues = build_cues(checked, voice_cues=voice_cues)
    if epilogue is not None:
        from whatamicraft.engine.script.quiz_cues import natural_profile
        cues = natural_profile(cues, pulse=True, card=checked,
                               epilogue=None if epilogue == 'auto' else epilogue)
    cues['animation_key'] = checked['id'] + (f':take{take}' if take else '')
    from copy import deepcopy
    from whatamicraft.engine.script.fragments import choreograph
    from whatamicraft.engine.visual.clue_scene import SHOTS
    cues = deepcopy(cues)
    seed = variation or cues['animation_key']
    choreograph(cues, seed, set(SHOTS) | {'signal','play','bubbles'}, reuse)
    rep = pc.validate_cues(cues)
    if not rep.ok:
        raise ValueError('Falló el control de ritmo cognitivo: ' + '; '.join(rep.failures))
    meta = dict(
        edition=10, variation=seed,
        library_sfx=[],
        style='standard',
        animation_key=cues['animation_key'],
        epilogue=cues.get('epilogue'),
        epilogue_id=cues.get('epilogue_id'),
        seconds=int(cues['total']),
        bpm=int(cues['bpm']),
        reveal=cues['reveal'],
        voice='alex-cached' if voice_wav else 'off',
        lines=[tc['text'] for tc in cues['text_cards']],
        shots=[cl['fact'] for cl in cues['clues']],
        cues=cues,
    )
    if intro == 'reaction_v2':
        from whatamicraft.engine.visual.reaction import reaction_frame
        cues['reaction'] = True
        cues['text_cards'][0]['text'] = 'What block makes this possible?'
        meta.update(intro_id=intro, intro_title='Reacción + primera pista',
                    intro_concept='reaction', intro_seconds=cues['clue1'], ab_variant='B')
        meta['lines'][0] = cues['text_cards'][0]['text']
        return (partial(reaction_frame, card=checked, cues=cues),
                partial(render_quiz_audio, cues=cues, voice_wav=voice_wav,
                        sfx_log=meta['library_sfx'])), meta
    if intro:
        from whatamicraft.engine.script.intro_specs import retime, title, concept
        from whatamicraft.engine.visual.intro_motion import episode_frame
        from whatamicraft.engine.sound.intro_audio import episode_audio
        updated, delta = retime(cues, intro)
        check_timing = pc.validate_cues(updated)
        if not check_timing.ok:
            raise ValueError('; '.join(check_timing.failures))
        meta.update(cues=updated, seconds=updated['total'], reveal=updated['reveal'],
                    epilogue=updated.get('epilogue'), intro_id=intro, intro_concept=concept(intro), intro_title=title(intro),
                    intro_seconds=updated['clue1'], lines=[c['text'] for c in updated['text_cards']])
        return (partial(episode_frame, original=cues, delta=delta, recipe=intro, card=checked),
                partial(episode_audio, original=cues, delta=delta, recipe=intro,
                        voice_wav=voice_wav, meta=meta)), meta
    return (
        partial(quiz_frame, card=checked, cues=cues),
        partial(render_quiz_audio, cues=cues, voice_wav=voice_wav, sfx_log=meta['library_sfx']),
    ), meta
