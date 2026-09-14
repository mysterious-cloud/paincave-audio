import json
import hashlib
import numpy as np
import pytest
import soundfile as sf
from core import apply_transition, process_preset


@pytest.mark.parametrize("rate", [44100, 48000])
@pytest.mark.parametrize("target", ["head", "tail"])
def test_effect_noop_preserves_every_sample(rate, target):
    audio = np.random.default_rng(42).uniform(-0.5, 0.5, (2, rate * 3))
    preset = {"name":"noop", "target":target, "duration":1, "effects":[]}
    result, offset = process_preset(audio, audio, rate, preset)
    assert result.shape == audio.shape
    np.testing.assert_allclose(result, audio, atol=1e-15)
    assert offset == 0


@pytest.mark.parametrize("rate", [44100, 48000])
@pytest.mark.parametrize("target,duration", [("head", 1), ("tail", 100)])
def test_swell_chaining_source_offset_is_exact(rate, target, duration):
    audio = np.random.default_rng(1).uniform(-0.5, 0.5, (1, rate * 4))
    swell = {"name":"swell", "mode":"swell", "target":target, "duration":duration, "capture_seconds":2, "effects":[]}
    result, offset = process_preset(audio, audio, rate, swell)
    assert offset == result.shape[1] - audio.shape[1] == rate * 2 - int(rate * .02)
    width = int(rate * .02)
    np.testing.assert_array_equal(result[:, offset + width:], audio[:, width:])
    swell = {**swell, "target": "head", "duration": 1}
    again, new_offset = process_preset(result, audio, rate, swell, head_offset=offset)
    assert new_offset == again.shape[1] - audio.shape[1]


@pytest.mark.parametrize("target", ["head", "tail"])
def test_decay_grows_by_exact_capture_length(target):
    audio = np.ones((1, 48000 * 3)) * .2
    preset = {"name":"decay", "mode":"decay", "target":target, "duration":1, "capture_seconds":2, "effects":[]}
    result, _ = process_preset(audio, audio, 48000, preset)
    assert result.shape[1] == 48000 * 5


def test_source_and_previous_outputs_never_overwritten(tmp_path):
    source = tmp_path / "source.wav"
    sf.write(source, np.ones(48000) * .2, 48000, subtype='PCM_24')
    before = source.read_bytes()
    with pytest.raises(FileExistsError): apply_transition(source, source, [])
    assert source.read_bytes() == before
    output = tmp_path / 'derived.wav'
    apply_transition(source, output, [])
    old_output = output.read_bytes()
    with pytest.raises(FileExistsError): apply_transition(source, output, [])
    assert output.read_bytes() == old_output
    record = json.loads(output.with_suffix('.wav.json').read_text())
    assert record['inputSha256'] == hashlib.sha256(before).hexdigest()
    assert record['outputSha256'] == hashlib.sha256(old_output).hexdigest()
    assert record['outputFrames'] == 48000
    assert sf.info(output).subtype == 'FLOAT'


def test_processing_failure_leaves_no_output(tmp_path, monkeypatch):
    source = tmp_path / 'source.wav'; output = tmp_path / 'derived.wav'
    sf.write(source, np.ones(48000) * .1, 48000)
    import core
    def fail(*args): raise RuntimeError('write failed')
    monkeypatch.setattr(core, 'copy_metadata', fail)
    with pytest.raises(RuntimeError): apply_transition(source, output, [])
    assert not output.exists()
    assert not output.with_suffix('.wav.json').exists()
    assert not list(tmp_path.glob('.audio-*'))


def test_float_output_retains_headroom(tmp_path):
    source = tmp_path / 'source.wav'; output = tmp_path / 'derived.wav'
    sf.write(source, np.full(480, 1.5), 48000, subtype='FLOAT')
    apply_transition(source, output, [])
    samples, _ = sf.read(output)
    assert np.all(samples == 1.5)
    record = json.loads(output.with_suffix('.wav.json').read_text())
    assert record['samplesAboveFullScale'] == 480


def test_invalid_inputs_fail_without_audio(tmp_path):
    source = tmp_path / 'empty.wav'
    sf.write(source, np.array([]), 48000)
    with pytest.raises(ValueError): apply_transition(source, tmp_path / 'out.wav', [])
    audio = np.ones((1, 100))
    with pytest.raises(ValueError): process_preset(audio, audio, 48000, {"name":"tiny", "target":"tail", "duration":1e-8, "effects":[]})


def test_batch_failure_is_nonzero_and_other_files_continue(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import cli, core, presets
    (tmp_path/'one.wav').write_bytes(b'fixture')
    (tmp_path/'two.wav').write_bytes(b'fixture')
    calls=[]
    def process(**kwargs):
        calls.append(kwargs['input_path'].name)
        if kwargs['input_path'].name == 'one.wav': raise RuntimeError('injected')
    monkeypatch.setattr(core, 'apply_transition', process)
    monkeypatch.setattr(presets, 'load_preset', lambda name: {})
    with pytest.raises(SystemExit) as error:
        cli.cmd_batch(SimpleNamespace(input_dir=str(tmp_path), output=str(tmp_path/'output'), preset='test'))
    assert error.value.code == 1
    assert calls == ['one.wav', 'two.wav']


def test_plugin_parameter_failure_is_fatal():
    from effects import _apply_plugin_params, instantiate_effect
    class Reject:
        parameters = {'known': None}
        def __setattr__(self, name, value): raise AttributeError('unsupported')
    with pytest.raises(ValueError, match='parameter known'):
        _apply_plugin_params(Reject(), None, 'local', {'known':1}, {})
    with pytest.raises(ValueError, match='exactly one'):
        instantiate_effect({'type':'Gain', 'plugin':'ambiguous'})
    from presets import validate_preset
    with pytest.raises(ValueError):
        validate_preset({'name':'invalid', 'target':'head', 'duration':1, 'effects':[{}]})
    with pytest.raises(ValueError):
        validate_preset({'name':'invalid', 'target':'head', 'duration':1, 'effects':[{'type':'Gain', 'params':{'gain_db':float('nan')}}]})


@pytest.mark.parametrize("rate", [44100, 48000])
def test_head_effect_after_swell_lands_on_source_position_with_exact_blends(rate):
    audio = np.random.default_rng(7).uniform(-0.5, 0.5, (2, rate * 4))
    swell = {"name": "swell", "mode": "swell", "target": "head", "duration": 1, "capture_seconds": 2, "effects": []}
    swelled, offset = process_preset(audio, audio, rate, swell)
    gain = {"name": "gain", "target": "head", "duration": 1, "effects": [{"type": "Gain", "params": {"gain_db": -12}}]}
    result, new_offset = process_preset(swelled, audio, rate, gain, head_offset=offset)
    g, xf, dur = 10 ** (-12 / 20), int(rate * .02), rate
    ramp = np.linspace(0, 1, xf)
    assert new_offset == offset and result.shape == swelled.shape
    np.testing.assert_array_equal(result[:, :offset], swelled[:, :offset])
    # Entry blend ramps the gain in over the swell's crossfade region; exit blend ramps it back out.
    np.testing.assert_allclose(result[:, offset:offset + xf], swelled[:, offset:offset + xf] * (1 + (g - 1) * ramp), atol=1e-6)
    np.testing.assert_allclose(result[:, offset + xf:offset + dur - xf], audio[:, xf:dur - xf] * g, atol=1e-6)
    np.testing.assert_allclose(result[:, offset + dur - xf:offset + dur], audio[:, dur - xf:dur] * (g + (1 - g) * ramp), atol=1e-6)
    np.testing.assert_array_equal(result[:, offset + dur:], audio[:, dur:])


def test_builtin_effects_keep_frame_count_under_chunked_processing(tmp_path):
    from pedalboard import Convolution, PitchShift
    from core import process_with_automation
    from effects import BUILTIN_EFFECTS
    audio = np.random.default_rng(3).uniform(-0.5, 0.5, (2, 48000 + 100))
    impulse = tmp_path / "ir.wav"
    sf.write(impulse, np.r_[1.0, np.zeros(99)], 48000)
    for name, effect in BUILTIN_EFFECTS.items():
        instance = effect(str(impulse)) if effect is Convolution else effect()
        assert process_with_automation(audio, 48000, [{"instance": instance, "automation": {}}]).shape == audio.shape, name
    # Latency-buffering effects return fewer frames, so they are not offered as built-ins.
    assert "PitchShift" not in BUILTIN_EFFECTS
    with pytest.raises(ValueError, match="sample count"):
        process_with_automation(audio, 48000, [{"instance": PitchShift(), "automation": {}}])


class FakeParameter:
    def __init__(self, kind, valid_values=None):
        self.type, self.valid_values = kind, valid_values


class FakePlugin:
    """Like pedalboard: rejects bad values, silently coerces a bool into a float and stores unknown names as plain attributes."""
    parameters = {"mix": FakeParameter(float), "wet": FakeParameter(float), "size": FakeParameter(float),
                  "freeze": FakeParameter(bool, [False, True]), "bypass": FakeParameter(bool, [False, True]),
                  "mode": FakeParameter(str, ["Hall", "Room"]), "program": FakeParameter(str, ["BlackHole", "Chorus"])}

    def __init__(self):
        object.__setattr__(self, "values", {})

    def __setattr__(self, name, value):
        if name not in self.parameters:
            return object.__setattr__(self, name, value)
        parameter = self.parameters[name]
        if parameter.type is bool and type(value) is not bool:
            raise ValueError(f"{name} should be a boolean")
        if parameter.type is str and value not in parameter.valid_values:
            raise ValueError(f"{name} not in list of valid values")
        if parameter.type is float and not 0 <= value <= 1:
            raise ValueError(f"{name} out of range")
        self.values[name] = float(value) if parameter.type is float else value


def test_registry_defaults_that_do_not_fit_are_skipped_but_explicit_params_stay_fatal(monkeypatch, capsys):
    import effects
    from vst_registry import VSTRegistry
    registry = VSTRegistry()
    registry.plugins = {"Fake": {"path": "/fake.vst3", "parameters": {
        "mix": {"min": 0.0, "max": 1.0, "default": 0.25},
        "wet": {"min": 0.0, "max": 1.0, "default": True},      # would be coerced to 1.0
        "size": {"min": 0.0, "max": 1.0, "default": 5.0},      # plugin rejects it
        "freeze": {"min": False, "max": True, "default": True},
        "bypass": {"min": False, "max": True, "default": 0.0},  # raw_value, not a bool
        "mode": {"min": None, "max": None, "default": "Room"},
        "program": {"min": None, "max": None, "default": 0.0},  # raw_value, not a choice
        "stale": {"min": 0.0, "max": 1.0, "default": 0.5},     # no longer exposed by the plugin
    }}}
    monkeypatch.setattr(effects, "load_plugin", lambda path: FakePlugin())
    effect = effects.instantiate_effect({"plugin": "Fake", "params": {"program": "Chorus"}}, registry)
    assert effect["instance"].values == {"mix": 0.25, "freeze": True, "mode": "Room", "program": "Chorus"}
    warnings = capsys.readouterr().err
    assert [name for name in registry.plugins["Fake"]["parameters"] if f"skipped registry default {name}:" in warnings] \
        == ["wet", "size", "bypass", "program", "stale"]
    for name, value in [("bypass", 0.0), ("program", "0.0"), ("size", 5.0), ("unknown", 1.0)]:
        with pytest.raises(ValueError, match=f"plugin parameter {name}"):
            effects.instantiate_effect({"plugin": "Fake", "params": {name: value}}, registry)
    # A misspelled param or automation name is fatal, not stored as a no-op attribute.
    for config in [{"params": {"mixx": 0.5}}, {"automation": {"mixx": {"from": 0, "to": 1}}}]:
        with pytest.raises(ValueError, match="plugin parameter mixx: plugin has no such parameter"):
            effects.instantiate_effect({"plugin": "Fake", **config}, registry)
    automated = effects.instantiate_effect({"plugin": "Fake", "automation": {"mix": {"from": 0, "to": 1}}}, registry)
    assert automated["automation"] == {"mix": {"from": 0, "to": 1}}
