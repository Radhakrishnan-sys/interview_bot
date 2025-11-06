# Testing Guide for Optimized Interview Bot

## Quick Test Checklist

### 1. Test TTS Interruption (CRITICAL)

**Scenario**: Verify AI speech stops immediately when user starts speaking

**Steps**:
1. Start the interview
2. Wait for AI to ask a question and start speaking
3. While AI is still speaking (mid-sentence), start talking
4. **Expected Result**: 
   - AI audio should stop within 100-200ms
   - Your speech should be captured correctly
   - AI should respond to what you said (not cut off)

**What to check in logs**:
```
[Transcript] Received: 'your words...' | AI Speaking: True
[INTERRUPT] User speech detected during AI speaking! Stopping TTS immediately.
[INTERRUPT] AI speaking flag cleared at X.XXXs
[INTERRUPT] 'stop_ai_audio' signal sent to client at X.XXXs
```

**What to check in browser console**:
```
[WebSocket] Interrupt signal received - stopping audio immediately
[Audio] Stopped current audio playback
```

### 2. Test Response Latency (CRITICAL)

**Scenario**: Verify AI responds quickly after you finish speaking

**Steps**:
1. Ask AI a question (e.g., "What is your name?")
2. Stop speaking and remain silent
3. Measure time until AI starts responding
4. **Expected Result**: 
   - Response should start within 1.5-3 seconds
   - Should be noticeably faster than before

**What to check in logs**:
```
[Silence] Detected. Processing user input: 'your question...'
[AI Response] Processing user input: 'your question'
[AI Response] LLM call starting at X.XXXs
[AI Response] LLM completed in X.XXXs: 'response text...'
[AI Response] TTS call starting at X.XXXs
[AI Response] TTS completed in X.XXXs, audio size: XXXX bytes
[AI Response] Total latency: X.XXXs (LLM: X.XXXs, TTS: X.XXXs, Send: X.XXXs)
```

### 3. Test VAD Sensitivity

**Scenario**: Verify speech detection is accurate and responsive

**Test A - Normal Speech**:
1. Speak at normal volume
2. Verify speech is detected quickly
3. Check logs for: `[VAD] 🎤 Speech detected`

**Test B - Silence Detection**:
1. Speak a sentence
2. Stop speaking
3. Should detect silence within 0.8-1.0 seconds
4. Check logs for: `[VAD] 🔇 Silence started` → `[VAD] ⏸️ Silence threshold reached`

**Test C - Quick Responses**:
1. Give very short answers (e.g., "yes", "ok")
2. Verify they're captured and processed

### 4. Test Edge Cases

**Test A - Multiple Interruptions**:
1. Start interview
2. Interrupt AI multiple times in succession
3. Verify each interruption works correctly
4. No audio overlap or confusion

**Test B - Rapid Fire**:
1. Answer questions very quickly
2. Start speaking immediately after AI finishes
3. Verify no response generation overlap

**Test C - Long Pauses**:
1. Start speaking
2. Pause mid-sentence for 1-2 seconds
3. Continue speaking
4. Verify it's treated as one continuous input (or two separate if silence threshold reached)

## Performance Benchmarks

### Target Metrics:
- **Interruption Response Time**: < 200ms
- **Silence Detection**: 0.8-1.0 seconds after speech stops
- **LLM Response Time**: 0.5-1.5 seconds
- **TTS Generation Time**: 0.5-1.0 seconds
- **Total User-to-AI Latency**: 1.5-3.0 seconds

### How to Measure:
Watch the server logs for timing information:
```
[AI Response] Total latency: 2.145s (LLM: 1.234s, TTS: 0.876s, Send: 0.035s)
```

## Common Issues & Solutions

### Issue 1: Audio continues playing after interruption
**Symptom**: AI keeps talking even when you start speaking
**Check**: 
- Browser console for `[Audio] Stopped current audio playback`
- Server logs for `[INTERRUPT]` messages
- Ensure WebSocket connection is stable

**Solution**: 
- Refresh browser page
- Check network connection
- Verify all code changes were applied

### Issue 2: Slow response times
**Symptom**: AI takes > 3 seconds to respond
**Check**:
- Server logs for timing breakdown
- Network latency (ping Azure endpoints)
- API rate limits

**Solution**:
- Reduce `max_tokens` in `gpt_sdk_flow.py`
- Check Azure region latency
- Verify API keys are valid

### Issue 3: Speech not detected
**Symptom**: You speak but nothing happens
**Check**:
- Microphone permissions in browser
- Audio levels in browser
- Server logs for `[Transcript]` messages

**Solution**:
- Check microphone is working
- Increase microphone volume
- Verify Deepgram API key is valid

### Issue 4: False silence detection
**Symptom**: Response triggered before you finish speaking
**Check**: Logs for `[VAD] ⏸️ Silence threshold reached`

**Solution**:
- Increase `SILENCE_THRESHOLD_SECONDS` in `config/config.py` (try 1.0 or 1.2)
- Speak more continuously without pauses

### Issue 5: Speech detection too slow
**Symptom**: Long delay before VAD detects speech
**Check**: Logs for `[VAD] 🎤 Speech detected`

**Solution**:
- Already optimized to minimum (1 frame)
- Check microphone audio levels
- Ensure `VAD_MODE=3` in config

## Debugging Commands

### Watch logs in real-time:
```bash
cd /home/digitide/Documents/inter1/Interview_bot
python app.py | grep -E "\[(VAD|Transcript|INTERRUPT|AI Response|Silence)\]"
```

### Check specific timing:
```bash
python app.py | grep "Total latency"
```

### Monitor interruptions only:
```bash
python app.py | grep INTERRUPT
```

## Browser Developer Tools

### Check WebSocket messages:
1. Open DevTools (F12)
2. Go to Network tab
3. Filter by "WS" (WebSocket)
4. Click on the WebSocket connection
5. View Messages tab

### Check audio playback:
1. Open DevTools Console
2. Look for `[Audio]` and `[WebSocket]` messages
3. Verify audio stops when expected

### Check microphone:
1. Open DevTools Console
2. Look for "Audio streaming started (raw PCM)"
3. Verify no errors from `getUserMedia`

## Configuration Tuning

If you need to adjust performance characteristics:

### For even faster interruption (may have more false triggers):
```python
# config/config.py
SILENCE_THRESHOLD_SECONDS = 0.6
VAD_MODE = 3
```

### For more conservative (less false triggers, slightly slower):
```python
# config/config.py
SILENCE_THRESHOLD_SECONDS = 1.2
VAD_MODE = 2
```

### For faster LLM responses (shorter answers):
```python
# backend/gpt_sdk_flow.py
max_tokens=100  # in generate_response()
```

## Success Criteria

✅ All tests pass
✅ Interruption works < 200ms
✅ Total latency < 3 seconds
✅ No audio overlap
✅ No duplicate responses
✅ Clean error-free logs

## Report Issues

If issues persist, collect:
1. Full server logs
2. Browser console logs
3. Network timing from DevTools
4. Description of steps to reproduce
5. Expected vs actual behavior
