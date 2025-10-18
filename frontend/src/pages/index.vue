<script setup>
const cfg = useRuntimeConfig()

const file = ref(null)
const uploading = ref(false)

const question = ref("")
const streaming = ref(false)
const connected = ref(false)
const messages = ref([])   // [{ role:'user'|'assistant', text }]
const sources = ref([])

const { $wsOnMessage, $wsSend, $wsIsConnected } = useNuxtApp()

onMounted(() => {
    // estado de conexión (poll ligero)
    const t = setInterval(() => { connected.value = $wsIsConnected() }, 300)
    onBeforeUnmount(() => clearInterval(t))

    // listener de stream
    $wsOnMessage((ev) => {
        let msg
        try { msg = JSON.parse(ev.data) } catch { return }
        if (msg.type === 'start') {
        streaming.value = true
        sources.value = msg.sources || []
        messages.value.push({ role: 'assistant', text: "" })
        } else if (msg.type === 'token') {
        const last = messages.value[messages.value.length - 1]
        if (last) last.text += msg.delta || ""
        } else if (msg.type === 'end') {
        streaming.value = false
        } else if (msg.type === 'error') {
        messages.value.push({ role: 'assistant', text: `⚠️ ${msg.message}` })
        }
    })
})

async function uploadPdf() {
    if (!file.value) return
    uploading.value = true
    const fd = new FormData()
    fd.append('file', file.value)
    try {
        const res = await fetch(`${cfg.public.BACKEND_URL}/upload`, { method: 'POST', body: fd })

        // lee como texto y trata de parsear
        const bodyText = await res.text()
        let json = null
        try { json = JSON.parse(bodyText) } catch {}

        if (!res.ok) {
        alert(`Upload error ${res.status}: ${json?.error || bodyText}`)
        return
        }
        if (!json || typeof json.ok === 'undefined') {
        alert('Respuesta inesperada del backend: ' + bodyText)
        return
        }
        if (!json.ok) {
        alert(`Error: ${json.error || json.warning || 'desconocido'}`)
        return
        }
        alert(`Indexado: ${json.chunks} chunks`)
    } catch (e) {
        alert('Error subiendo PDF: ' + e)
    } finally {
        uploading.value = false
    }
}

function ask() {
    const q = question.value.trim()
    if (!q) return
    messages.value.push({ role:'user', text:q })
    $wsSend({ question: q })     // se encola si no está conectado
    question.value = ""
}
</script>

<template>
    <!-- CONTENEDOR CENTRADO -->
    <main class="wrap">
        <section class="card">
        <h1>RAG Chat</h1>

        <div class="box">
            <label>Subir PDF</label>
            <div class="row">
            <input type="file" accept="application/pdf"
                    @change="e => file = (e.target)?.files?.[0] || null" />
            <button :disabled="uploading" @click="uploadPdf" class="btn dark">
                {{ uploading ? 'Subiendo…' : 'Indexar' }}
            </button>
            </div>
        </div>

        <div class="box">
            <label>Pregunta</label>
            <input v-model="question" @keydown.enter="ask"
                placeholder="Escribe tu pregunta…" class="input" />
            <button :disabled="!connected" @click="ask" class="btn primary">
            {{ connected ? 'Preguntar' : 'Conectando…' }}
            </button>

            <div v-if="sources.length" class="sources">
            <strong>Fuentes:</strong>
            <span v-for="(s,i) in sources" :key="i">
                <!-- muestra meta si no hay id -->
                [{{ i+1 }}:
                <template v-if="s.id">{{ s.id }}</template>
                <template v-else-if="s.source">{{ s.source }}#{{ s.chunk }}</template>
                <template v-else>sin-id</template>
                (sim={{ (s.sim ?? 0).toFixed(2) }})
                ]
            </span>
            </div>
        </div>

        <div class="box chat">
            <div v-for="(m,i) in messages" :key="i" class="msg" :class="m.role">
            <div class="who">{{ m.role === 'user' ? 'Tú' : 'Asistente' }}</div>
            <div class="text">{{ m.text }}</div>
            </div>
            <div v-if="streaming" class="typing">Escribiendo…</div>
        </div>
        </section>
    </main>
</template>

<style scoped>
/* CENTRADO general */
.wrap {
    min-height: 100vh;
    display: grid;
    place-items: center;
    background: #f6f7fb;
    padding: 24px;
}

/* tarjeta central */
.card {
    width: min(820px, 92vw);
    background: #fff;
    border-radius: 16px;
    box-shadow: 0 10px 24px rgba(0,0,0,.08);
    padding: 24px;
}

/* títulos */
h1 {
    font-size: 28px;
    margin: 0 0 12px 0;
}

/* secciones */
.box { margin: 14px 0; }
.row { display: flex; gap: 10px; align-items: center; }

label { font-weight: 600; display:block; margin-bottom: 6px; }

.input {
    width: 100%;
    padding: 10px 12px;
    border: 1px solid #dadde3;
    border-radius: 10px;
    margin-bottom: 10px;
    background: #fff;
}

/* botones */
.btn {
    padding: 10px 14px;
    border-radius: 10px;
    border: none;
    cursor: pointer;
}
.btn:disabled { opacity: .5; cursor: not-allowed; }
.btn.primary { background:#2563eb; color:#fff; }
.btn.dark { background:#111; color:#fff; }

/* chat */
.chat {
    max-height: 50vh;
    overflow: auto;
    border: 1px solid #eceff4;
    border-radius: 12px;
    padding: 12px;
    background: #fafbff;
}
.msg { margin: 10px 0; }
.msg .who { font-weight: 600; margin-bottom: 4px; }
.msg.user .who { color: #111; }
.msg.assistant .who { color: #2563eb; }
.text { white-space: pre-wrap; }
.typing { opacity:.6; font-style: italic; }

.sources { font-size: 12px; opacity:.8; margin-top: 6px; }
</style>
