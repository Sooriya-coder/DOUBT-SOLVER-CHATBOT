// ---- DOM refs ----
const chatContainer = document.getElementById('chat-container');
const userInput = document.getElementById('user-input');
const sendBtn = document.getElementById('send-btn');
const audioPlayer = document.getElementById('tts-audio');
const streakCount = document.getElementById('streak-count');
const qTodayCount = document.getElementById('q-today-count');
const streakBoard = document.getElementById('streak-board');
const mistakeModal = document.getElementById('mistake-modal');
const teacherModal = document.getElementById('teacher-modal');
const languageSelect = document.getElementById('language-select');
const modeSelect = document.getElementById('mode-select');
const targetLanguageSelect = document.getElementById('target-language-select');
const mistakeBtn = document.getElementById('mistake-btn');
const teacherModeBtn = document.getElementById('teacher-mode-btn');

// ---- API base ----
const isBackendOrigin =
    window.location.origin === 'http://127.0.0.1:8000' ||
    window.location.origin === 'http://localhost:8000';
const API_BASE = isBackendOrigin ? '' : 'http://127.0.0.1:8000';
const apiUrl = (path) => `${API_BASE}${path}`;

// ---- Session ----
let isTyping = false;
const currentUsername = 'student_' + Math.floor(Math.random() * 9000 + 1000);

function getLang() {
    return languageSelect ? languageSelect.value : 'hinglish';
}

function getMode() {
    return modeSelect ? modeSelect.value : 'chat';
}

function getTargetLang() {
    return targetLanguageSelect ? targetLanguageSelect.value : 'english';
}

function applyModeUI() {
    const translateMode = getMode() === 'translate';
    if (streakBoard) streakBoard.style.display = translateMode ? 'none' : '';
    if (mistakeBtn) mistakeBtn.style.display = translateMode ? 'none' : '';
    if (teacherModeBtn) teacherModeBtn.style.display = translateMode ? 'none' : '';
    if (languageSelect) languageSelect.disabled = translateMode;
    if (targetLanguageSelect) targetLanguageSelect.disabled = !translateMode;
    if (userInput) {
        userInput.placeholder = translateMode
            ? 'Type text to translate...'
            : 'Type your Science/Math doubt...';
    }
}

window.onload = () => {
    applyModeUI();
    setTimeout(() => {
        appendMessage('bot', 'Welcome! Use **Translate Mode** for translation or **Chat Mode** for NCERT Q&A.', false);
    }, 300);
};

function createAudioControls(textToRead) {
    const btn = document.createElement('button');
    btn.className = 'audio-controls';
    btn.innerHTML = '<i class="fa-solid fa-volume-high"></i> Listen';

    btn.onclick = async () => {
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Loading...';
        try {
            const res = await fetch(apiUrl('/api/tts'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: textToRead, language: getLang() })
            });
            if (res.ok) {
                const blob = await res.blob();
                audioPlayer.src = URL.createObjectURL(blob);
                audioPlayer.play();
                btn.innerHTML = '<i class="fa-solid fa-stop"></i> Playing';
                audioPlayer.onended = () => { btn.innerHTML = '<i class="fa-solid fa-volume-high"></i> Listen'; };
            } else {
                btn.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> TTS Error';
            }
        } catch {
            btn.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> TTS Error';
        }
    };
    return btn;
}

function createConceptMap(concepts) {
    if (!concepts || concepts.length === 0) return null;
    const div = document.createElement('div');
    div.className = 'concept-map';
    div.innerHTML = '<h4><i class="fa-solid fa-diagram-project"></i> Related Concepts</h4>';
    const tags = document.createElement('div');
    tags.className = 'concept-tags';
    concepts.forEach((c) => {
        const span = document.createElement('span');
        span.className = 'c-tag';
        span.textContent = c;
        tags.appendChild(span);
    });
    div.appendChild(tags);
    return div;
}

function createPracticeSection(questions) {
    if (!questions || questions.length === 0) return null;
    const div = document.createElement('div');
    div.className = 'practice-section';
    div.innerHTML = '<h4><i class="fa-solid fa-dumbbell"></i> Practice Questions</h4>';
    questions.forEach((q) => {
        const qDiv = document.createElement('div');
        qDiv.className = 'pq-item';
        const diff = q.difficulty || 'Medium';
        qDiv.innerHTML = `<span class="pq-diff diff-${diff}">${diff}</span>${q.question}`;
        div.appendChild(qDiv);
    });
    return div;
}

function appendMessage(sender, content, isJson = false) {
    const msgDiv = document.createElement('div');
    msgDiv.classList.add('message', sender);

    if (sender === 'bot') {
        if (typeof content === 'object') {
            const explDiv = document.createElement('div');
            explDiv.innerHTML = marked.parse(content.explanation || content.translated_text || '');
            msgDiv.appendChild(explDiv);
            
            if (content.explanation) {
                msgDiv.appendChild(createAudioControls(content.explanation));
            }
            
            const cmap = createConceptMap(content.concept_map);
            if (cmap) msgDiv.appendChild(cmap);
            
            const pqs = createPracticeSection(content.practice_questions);
            if (pqs) msgDiv.appendChild(pqs);

            if (content.study_details) {
                const sDetails = document.createElement('div');
                sDetails.className = 'study-details';
                sDetails.innerHTML = `<h4><i class="fa-solid fa-book-open"></i> Study Details</h4><p>${content.study_details}</p>`;
                msgDiv.appendChild(sDetails);
            }
        } else {
            msgDiv.innerHTML = marked.parse(String(content));
        }
    } else {
        msgDiv.textContent = String(content);
    }

    chatContainer.appendChild(msgDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function showTypingIndicator() {
    isTyping = true;
    const div = document.createElement('div');
    div.classList.add('message', 'bot');
    div.id = 'typing-indicator';
    div.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span></div>';
    chatContainer.appendChild(div);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function removeTypingIndicator() {
    isTyping = false;
    const el = document.getElementById('typing-indicator');
    if (el) el.remove();
}

async function sendChatMessage(text) {
    const res = await fetch(apiUrl('/api/chat'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, username: currentUsername, language: getLang() })
    });
    const data = await res.json().catch(() => null);

    if (!res.ok) {
        appendMessage('bot', `Server Error (${res.status}): ${data?.detail || data?.explanation || 'Unknown error'}`, false);
        return;
    }

    if (data?.streak !== undefined) streakCount.textContent = data.streak;
    if (data?.questions_today !== undefined) qTodayCount.textContent = data.questions_today;
    appendMessage('bot', data, true);
}

async function sendTranslateMessage(text) {
    const res = await fetch(apiUrl('/api/translate'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            text,
            source_language: 'auto',
            target_language: getTargetLang()
        })
    });
    const data = await res.json().catch(() => null);

    if (!res.ok) {
        appendMessage('bot', `Translate Error (${res.status}): ${data?.detail || 'Unknown error'}`, false);
        return;
    }

    appendMessage('bot', data);
}

async function sendMessage() {
    const text = userInput.value.trim();
    if (!text || isTyping) return;
    appendMessage('user', text);
    userInput.value = '';
    showTypingIndicator();

    try {
        if (getMode() === 'translate') {
            await sendTranslateMessage(text);
        } else {
            await sendChatMessage(text);
        }
    } catch (err) {
        appendMessage('bot', `**Connection failed!** Check backend at \`http://127.0.0.1:8000\`\n\nError: ${err?.message || 'Network request failed'}`, false);
    } finally {
        removeTypingIndicator();
    }
}

sendBtn.addEventListener('click', sendMessage);
userInput.addEventListener('keypress', (e) => { if (e.key === 'Enter') sendMessage(); });

if (modeSelect) {
    modeSelect.addEventListener('change', () => {
        applyModeUI();
        if (getMode() === 'translate') {
            appendMessage('bot', 'Translator mode active. Enter text and choose target language.', false);
        } else {
            appendMessage('bot', 'Chat mode active. Ask NCERT Class 9-10 Science/Math questions.', false);
        }
    });
}

if (languageSelect) {
    languageSelect.addEventListener('change', () => {
        const names = { hinglish: 'Hinglish', tanglish: 'Tanglish', english: 'English' };
        appendMessage('bot', `Language switched to **${names[getLang()]}**.`, false);
    });
}

if (targetLanguageSelect) {
    targetLanguageSelect.addEventListener('change', () => {
        appendMessage('bot', `Translation target set to **${getTargetLang()}**.`, false);
    });
}

document.getElementById('mistake-btn').onclick = () => mistakeModal.classList.add('active');
document.getElementById('close-mistake').onclick = () => mistakeModal.classList.remove('active');

document.getElementById('analyze-btn').onclick = async () => {
    const wrongAns = document.getElementById('mistake-input').value.trim();
    if (!wrongAns) return;
    mistakeModal.classList.remove('active');
    appendMessage('user', `Mistake Analysis Request: "${wrongAns}"`);
    showTypingIndicator();
    try {
        const res = await fetch(apiUrl('/api/analyze-mistake'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ wrong_answer: wrongAns, language: getLang() })
        });
        const data = await res.json().catch(() => null);
        if (res.ok) appendMessage('bot', { explanation: data?.explanation || '', concept_map: [], practice_questions: [] }, true);
        else appendMessage('bot', `Server Error (${res.status}): ${data?.detail || 'Unknown error'}`, false);
    } finally {
        removeTypingIndicator();
    }
};

document.getElementById('teacher-mode-btn').onclick = async () => {
    teacherModal.classList.add('active');
    const content = document.getElementById('teacher-analytics-content');
    content.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Loading...';
    try {
        const res = await fetch(apiUrl('/api/teacher/dashboard'));
        const data = await res.json();
        if (!data.length) {
            content.innerHTML = 'No questions asked yet.';
            return;
        }
        content.innerHTML = '';
        data.forEach((item, i) => {
            const div = document.createElement('div');
            div.className = 'a-item';
            div.innerHTML = `<span><strong>#${i + 1} ${item.topic}</strong></span><span>${item.count} questions</span>`;
            content.appendChild(div);
        });
    } catch {
        content.innerHTML = 'Error loading data.';
    }
};

document.getElementById('close-teacher').onclick = () => teacherModal.classList.remove('active');
