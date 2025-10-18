// Plugin WebSocket con reconexión y cola de envíos
export default defineNuxtPlugin(() => {
    const cfg = useRuntimeConfig()
    const url = cfg.public.BACKEND_URL.replace('http', 'ws') + '/ws'

    let ws: WebSocket | null = null
    let connected = false
    const listeners: ((ev: MessageEvent) => void)[] = []
    const sendQueue: any[] = []

    const flushQueue = () => {
        while (connected && sendQueue.length && ws) {
        const obj = sendQueue.shift()
        try { ws.send(JSON.stringify(obj)) } catch { /* ignore */ }
        }
    }

    const connect = () => {
        try {
        ws = new WebSocket(url)

        ws.addEventListener('open', () => {
            connected = true
            console.log('[WS] conectado')
            flushQueue()
        })

        ws.addEventListener('close', () => {
            connected = false
            console.warn('[WS] cerrado, reintentando…')
            setTimeout(connect, 800) // reconectar
        })

        ws.addEventListener('error', (e) => {
            console.warn('[WS] error', e)
        })

        ws.addEventListener('message', (ev) => {
            for (const fn of listeners) fn(ev)
        })
        } catch (e) {
        console.warn('[WS] fallo al crear socket', e)
        setTimeout(connect, 1200)
        }
    }

    const onMessage = (fn: (ev: MessageEvent) => void) => {
        listeners.push(fn)
    }

    const sendJson = (obj: any) => {
        if (!ws || ws.readyState !== 1) {
        // no conectado: encola
        sendQueue.push(obj)
        return
        }
        ws.send(JSON.stringify(obj))
    }

    const isConnected = () => connected

    connect()

    // expone helpers a la app
    return { provide: { wsOnMessage: onMessage, wsSend: sendJson, wsIsConnected: isConnected } }
})
