package org.chopinstudio.mobile

import android.content.Context
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class PackagedEngineTest {
    private fun python(context: Context): Python {
        if (!Python.isStarted()) Python.start(AndroidPlatform(context))
        return Python.getInstance()
    }

    @Test fun packagedDependenciesEvaluateCompleteMidiAndKeepOnlyProgress() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val python = python(context)
        val builtins = python.getModule("builtins")
        val env = builtins.callAttr("dict")
        val root = File(context.cacheDir, "mobile-instrumentation").apply {
            deleteRecursively()
            mkdirs()
        }
        env.callAttr("__setitem__", "root_path", root.path)
        val installed = context.assets.open("content.json").bufferedReader().use { it.readText() }
        env.callAttr("__setitem__", "installed", installed)
        try {
            builtins.callAttr("exec", """
                import json, sqlite3, time
                from pathlib import Path
                import mido
                from rapidfuzz import fuzz
                from chopin.certification_matching import written_attacks
                from chopin.learning_matching import reference_groups
                from chopin.learning_definition import lesson
                from chopin.mobile_content import MobileSource, descriptor, manifest
                from chopin.mobile_studio import MobileStudio

                assert fuzz.ratio('piano','piano') == 100
                assert MobileSource(json.loads(installed)).entries['e25-1']
                bundle = lesson()
                matched = sum(len(notes) for _, notes in written_attacks(bundle))
                claim = {'status': 'approved', 'at': 'fixture', 'take': 'synthetic', 'matched': matched}
                snapshot = manifest([descriptor(bundle, [], claim)])
                studio = MobileStudio(root_path, snapshot)
                studio.foreground = True
                studio.recorder.set_device_connected(True)
                studio.dispatch('workspace', {'value': 'learning'})
                studio.dispatch('continue', {'enabled': False})
                studio.dispatch('hand', {'hand': 'left'})
                for _ in range(3):
                    state = studio.dispatch('start', {})
                    target = state['target']
                    assert state['score_visible']
                    xml = studio.dispatch('score', {'target_id': target['id'], 'hand': 'left'})[0]['xml']
                    assert '<sign>F</sign>' in xml and '<staves>1</staves>' in xml
                    for staff in reference_groups(bundle, target['start'], target['end'], hand='left'):
                        for attack in staff:
                            for note in attack['notes']:
                                studio.recorder.receive(mido.Message('note_on', note=note['pitch'], velocity=70))
                                studio.recorder.receive(mido.Message('note_off', note=note['pitch'], velocity=21))
                    finished = studio.dispatch('finish', {})
                    assert finished['latest']['passed'], finished['latest']
                assert finished['progress']['completed'] == 1
                hidden = studio.dispatch('start', {})
                assert not hidden['score_visible']
                assert studio.dispatch('peek', {})['active']['assisted']
                studio.dispatch('manual', {'chunk': 0, 'learnt': True})
                studio.close()

                files = [file.name for file in Path(root_path).rglob('*') if file.is_file()]
                assert files == ['studio.sqlite3'], files
                with sqlite3.connect(Path(root_path) / 'studio.sqlite3') as db:
                    assert db.execute('select count(*) from sessions').fetchone() == (0,)
                    assert db.execute('select count(*) from learning_attempts').fetchone() == (0,)
                reopened = MobileStudio(root_path, snapshot)
                state = reopened.dispatch('state', {})
                assert state['active'] is None and state['latest'] is None
                assert state['progress']['completed'] == 1 and state['flags'][0]['learnt']
                reopened.close()
            """.trimIndent(), env)
        } finally {
            root.deleteRecursively()
        }
    }

    @Test fun activityRecreationRetainsTheProcessOwnedTakeUntilDiscard() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val studio = PhoneRuntime.engine(context)
        val recorder = studio.get("recorder")!!
        recorder.callAttr("set_device_connected", true)
        recorder.callAttr("start")
        val active = recorder.get("active")!!.toString()
        try {
            ActivityScenario.launch(MainActivity::class.java).use { scenario ->
                scenario.recreate()
                assertTrue(PhoneRuntime.engine(context) === studio)
                assertTrue(recorder.get("active").toString() == active)
            }
        } finally {
            val discarded = java.util.concurrent.CountDownLatch(1)
            PhoneRuntime.discard { discarded.countDown() }
            assertTrue(discarded.await(5, java.util.concurrent.TimeUnit.SECONDS))
        }
        assertTrue(PhoneRuntime.engine(context).get("recorder")!!.get("active") == null)
    }

    @Test fun nativeAndPythonUseTheSameMonotonicClockUnderTheEmulator() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val time = python(context).getModule("time")
        val before = System.nanoTime()
        val timestamp = time.callAttr("monotonic_ns").toLong()
        val after = System.nanoTime()
        assertTrue(timestamp in before..after)
    }
}
