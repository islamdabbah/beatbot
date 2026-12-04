#pragma once
#include <juce_core/juce_core.h>
#include <juce_events/juce_events.h>
#include <functional>
#include <deque>
#include <cstdlib>

// Talks to the local Python service ("mixeldabbah service": one JSON line in,
// one JSON line out). Runs on its own thread so the DAW audio/UI threads never
// block. Replies come back on the message thread.
class Sidecar : private juce::Thread
{
public:
    // command example on Windows: "py -3 -m mixeldabbah service" (or a bundled exe); NOT run on Windows yet
    explicit Sidecar (juce::String commandLine)
        : juce::Thread ("BeatBot sidecar"), command (std::move (commandLine)) { startThread(); }
    ~Sidecar() override { signalThreadShouldExit(); wake.signal(); stopThread (3000); }

    // Prefer the python the installer put in <ProgramData>/BeatBot/python (absolute path,
    // no PATH dependency); else "py -3". Untested on Windows.
    static juce::String defaultCommand()
    {
        if (auto* env = std::getenv ("BEATBOT_SIDECAR_CMD"))   // test harness / CI override
            if (*env != 0) return juce::String (juce::CharPointer_UTF8 (env));
        // installer puts python in %ProgramData%\BeatBot\python (same path for every user);
        // JUCE ChildProcess::start with wantStdOut|wantStdErr uses CREATE_NO_WINDOW on Windows,
        // so python.exe runs hidden without flashing a console while preserving stderr/stdout diagnostics.
        auto pyDir = juce::File::getSpecialLocation (juce::File::commonApplicationDataDirectory)
                         .getChildFile ("BeatBot").getChildFile ("python");
        auto py = pyDir.getChildFile ("python.exe");
        if (py.existsAsFile())
            return py.getFullPathName().quoted() + " -m mixeldabbah service";
        auto pyw = pyDir.getChildFile ("pythonw.exe");
        if (pyw.existsAsFile())
            return pyw.getFullPathName().quoted() + " -m mixeldabbah service";
        return {};   // no system Python fallback: the installer always provides the private one
    }

    using Reply = std::function<void (const juce::var&)>;

    void send (const juce::var& request, Reply onReply)
    {
        { const juce::ScopedLock sl (lock); queue.push_back ({ juce::JSON::toString (request, true), std::move (onReply) }); }
        wake.signal();
    }

    bool isRunning() const { return running.load(); }
    juce::String getLastDebug() const { const juce::ScopedLock sl (lock); return lastDebug; }

private:
    struct Job { juce::String line; Reply reply; };

    void run() override
    {
        running = true;
        while (! threadShouldExit())
        {
            Job job;
            { const juce::ScopedLock sl (lock);
              if (! queue.empty()) { job = std::move (queue.front()); queue.pop_front(); } }
            if (job.line.isEmpty()) { wake.wait (200); continue; }

            // JUCE's ChildProcess has no stdin pipe, so each request goes through a
            // temp file and --reply-file receives the UTF-8 JSON reply cleanly.
            auto tmpDir  = juce::File::getSpecialLocation (juce::File::tempDirectory);
            auto reqFile = tmpDir.getNonexistentChildFile ("med_req", ".json");
            auto repFile = tmpDir.getNonexistentChildFile ("med_rep", ".json");
            reqFile.replaceWithText (job.line);
            juce::ChildProcess oneShot;
            juce::var parsed;
            juce::StringArray tokens;
            tokens.addTokens (command, true);
            for (auto& tok : tokens)
                tok = tok.unquoted();
            tokens.add ("--request-file");
            tokens.add (reqFile.getFullPathName());
            tokens.add ("--reply-file");
            tokens.add (repFile.getFullPathName());
            if (command.isNotEmpty() && oneShot.start (tokens, juce::ChildProcess::wantStdOut | juce::ChildProcess::wantStdErr))
            {
                auto out = oneShot.readAllProcessOutput().trim();
                oneShot.waitForProcessToFinish (180000);
                const auto rc = oneShot.getExitCode();
                juce::String raw = repFile.existsAsFile() ? repFile.loadFileAsString().trim()
                                                          : (out.fromLastOccurrenceOf ("\n", false, false).isNotEmpty()
                                                                 ? out.fromLastOccurrenceOf ("\n", false, false) : out);
                parsed = juce::JSON::parse (raw);
                if (! parsed.isObject())
                {
                    auto* o = new juce::DynamicObject();
                    o->setProperty ("ok", false);
                    o->setProperty ("error", "sidecar invalid JSON (rc=" + juce::String (rc) + "): "
                                             + (raw.isNotEmpty() ? raw : out).substring (0, 240));
                    parsed = juce::var (o);
                }
                const juce::ScopedLock sl (lock);
                lastDebug = "cmd=" + command + " rc=" + juce::String (rc) + " rep=" + juce::String ((int) repFile.existsAsFile()) + " out=" + out.substring (0, 200);
            }
            else
            {
                auto* o = new juce::DynamicObject();
                o->setProperty ("ok", false); o->setProperty ("error", command.isEmpty() ? juce::String ("internal engine not found: reinstall BeatBot")
                                                                      : "could not start: " + command);
                parsed = juce::var (o);
                const juce::ScopedLock sl (lock);
                lastDebug = "start_failed cmd=" + command;
            }
            auto cb = job.reply;
            juce::MessageManager::callAsync ([cb, parsed] { if (cb) cb (parsed); });
            reqFile.deleteFile();
            repFile.deleteFile();
        }
        running = false;
    }

    void failAll (const juce::String& why)
    {
        const juce::ScopedLock sl (lock);
        for (auto& j : queue)
        {
            auto* o = new juce::DynamicObject();
            o->setProperty ("ok", false); o->setProperty ("error", why);
            auto cb = j.reply; juce::var v (o);
            juce::MessageManager::callAsync ([cb, v] { if (cb) cb (v); });
        }
        queue.clear();
    }

    juce::String command, lastDebug;
    juce::CriticalSection lock;
    juce::WaitableEvent wake;
    std::deque<Job> queue;
    std::atomic<bool> running { false };
};
