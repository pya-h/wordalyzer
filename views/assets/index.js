const RENDER_CHUNK_ROWS = 40
const PROGRESS_SHOW_DELAY_MS = 100
const EXPORT_CHUNK_ROWS = 40
const EXPORT_PAIR_WIDTH = 280
const EXPORT_ROW_HEIGHT = 38
const EXPORT_HEADER_HEIGHT = 84
const EXPORT_PADDING = 20
const SAFE_CANVAS_WIDTH = 14000
const SAFE_CANVAS_HEIGHT = 12000

const TABLE_PROGRESS_IDS = {
    wrapper: 'table-progress-wrapper',
    label: 'table-progress-label',
    percent: 'table-progress-percent',
    fill: 'table-progress-fill',
}

const EXPORT_PROGRESS_IDS = {
    wrapper: 'export-progress-wrapper',
    label: 'export-progress-label',
    percent: 'export-progress-percent',
    fill: 'export-progress-fill',
}

let activeRenderToken = 0
let activeExportToken = 0
let currentDatasetName = 'dataset'
let currentRenderedMarker = '#'
let currentRenderedItems = []

// yields to the browser macrotask queue so large dom or canvas batches keep the ui responsive
const yieldToBrowser = () => new Promise(resolve => setTimeout(resolve, 0))

const setProgressBar = (ids, visible, percent, label) => {
    const wrapper = document.getElementById(ids.wrapper)
    if (!wrapper) return
    wrapper.style.display = visible ? 'block' : 'none'
    const fill = document.getElementById(ids.fill)
    const pct = document.getElementById(ids.percent)
    const text = document.getElementById(ids.label)
    const clamped = Math.max(0, Math.min(100, Math.round(percent)))
    if (fill) fill.style.width = `${clamped}%`
    if (pct) pct.textContent = `${clamped}%`
    if (text) text.textContent = label
}

const buildExportFilename = (extension) => {
    const cleanDataset = (currentDatasetName || 'dataset')
        .replace(/[^A-Za-z0-9._-]+/g, '_')
        .replace(/^_+|_+$/g, '') || 'dataset'
    const markerLabel = currentRenderedMarker ? 'marker' : 'all'
    return `${cleanDataset}-${markerLabel}-words.${extension}`
}

const setExportBusy = (busy) => {
    const imgBtn = document.getElementById('btnExportImage')
    const xlsxBtn = document.getElementById('btnExportExcel')
    if (imgBtn) imgBtn.disabled = busy
    if (xlsxBtn) xlsxBtn.disabled = busy
}

const setExportStatus = (message, isError = false) => {
    const statusEl = document.getElementById('export-status-message')
    if (!statusEl) return
    if (!message) {
        statusEl.style.display = 'none'
        statusEl.textContent = ''
        statusEl.classList.remove('is-error')
        return
    }
    statusEl.style.display = 'block'
    statusEl.textContent = message
    statusEl.classList.toggle('is-error', isError)
}

const openExportModal = () => {
    const modal = document.getElementById('export-modal')
    if (!modal) return
    const subtitle = document.getElementById('export-modal-subtitle')
    const markerText = currentRenderedMarker ? `marker '${currentRenderedMarker}'` : 'all words'
    if (subtitle) {
        subtitle.textContent = `${currentRenderedItems.length.toLocaleString()} words (${markerText}) — choose a format:`
    }
    setExportBusy(false)
    setExportStatus('')
    setProgressBar(EXPORT_PROGRESS_IDS, false, 0, 'Preparing export...')
    modal.style.display = 'flex'
}

const closeExportModal = () => {
    activeExportToken++
    const modal = document.getElementById('export-modal')
    if (modal) modal.style.display = 'none'
    setExportBusy(false)
    setExportStatus('')
    setProgressBar(EXPORT_PROGRESS_IDS, false, 0, 'Preparing export...')
}

const promptSaveFileHandle = async (suggestedName, description, mimeType, extension) => {
    if (typeof window.showSaveFilePicker !== 'function') {
        return { handle: null, cancelled: false }
    }
    try {
        const handle = await window.showSaveFilePicker({
            suggestedName,
            types: [{
                description,
                accept: { [mimeType]: [`.${extension}`] },
            }],
        })
        return { handle, cancelled: false }
    } catch (err) {
        if (err && err.name === 'AbortError') {
            return { handle: null, cancelled: true }
        }
        return { handle: null, cancelled: false }
    }
}

const triggerBlobDownload = (blob, filename) => {
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const writeBlobOutput = async (handle, blob, fallbackFilename) => {
    if (!blob || blob.size === 0) {
        throw new Error('Generated file was empty.')
    }
    if (handle) {
        const writable = await handle.createWritable()
        try {
            await writable.write(blob)
            await writable.close()
        } catch (err) {
            await writable.abort().catch(() => {})
            throw err
        }
        return
    }
    triggerBlobDownload(blob, fallbackFilename)
}

const computeExportCanvasLayout = (totalItems) => {
    let pairColumns = 2
    while (
        Math.ceil(totalItems / pairColumns) * EXPORT_ROW_HEIGHT + EXPORT_HEADER_HEIGHT + EXPORT_PADDING * 2 > SAFE_CANVAS_HEIGHT
        && (pairColumns + 2) * EXPORT_PAIR_WIDTH + EXPORT_PADDING * 2 <= SAFE_CANVAS_WIDTH
    ) {
        pairColumns += 2
    }

    const totalRows = Math.max(1, Math.ceil(totalItems / pairColumns))
    const maxBodyHeight = SAFE_CANVAS_HEIGHT - EXPORT_HEADER_HEIGHT - EXPORT_PADDING * 2
    const rowHeight = Math.min(EXPORT_ROW_HEIGHT, Math.max(22, Math.floor(maxBodyHeight / totalRows)))
    const width = pairColumns * EXPORT_PAIR_WIDTH + EXPORT_PADDING * 2
    const height = Math.min(SAFE_CANVAS_HEIGHT, EXPORT_PADDING * 2 + EXPORT_HEADER_HEIGHT + totalRows * rowHeight)
    const canRetina = width * 2 <= SAFE_CANVAS_WIDTH && height * 2 <= SAFE_CANVAS_HEIGHT && (width * height * 4) <= 32000000
    const scale = canRetina ? 2 : 1

    return { pairColumns, totalRows, rowHeight, width, height, scale }
}

const fitCanvasText = (ctx, text, maxWidth) => {
    if (ctx.measureText(text).width <= maxWidth) return text
    let trimmed = text
    while (trimmed.length > 1 && ctx.measureText(`${trimmed}...`).width > maxWidth) {
        trimmed = trimmed.slice(0, -1)
    }
    return `${trimmed}...`
}

const drawRoundedRect = (ctx, x, y, width, height, radius) => {
    ctx.beginPath()
    ctx.moveTo(x + radius, y)
    ctx.lineTo(x + width - radius, y)
    ctx.quadraticCurveTo(x + width, y, x + width, y + radius)
    ctx.lineTo(x + width, y + height - radius)
    ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height)
    ctx.lineTo(x + radius, y + height)
    ctx.quadraticCurveTo(x, y + height, x, y + height - radius)
    ctx.lineTo(x, y + radius)
    ctx.quadraticCurveTo(x, y, x + radius, y)
    ctx.closePath()
}

const renderTableToPngBlob = async (items, layout, token) => {
    const canvas = document.createElement('canvas')
    canvas.width = layout.width * layout.scale
    canvas.height = layout.height * layout.scale

    try {
        const ctx = canvas.getContext('2d')
        if (!ctx) throw new Error('Canvas 2D context is unavailable.')
        ctx.scale(layout.scale, layout.scale)

        ctx.fillStyle = '#ffffff'
        ctx.fillRect(0, 0, layout.width, layout.height)

        const tableWidth = layout.pairColumns * EXPORT_PAIR_WIDTH
        const tableLeft = EXPORT_PADDING
        const titleBottom = EXPORT_PADDING + 34

        ctx.fillStyle = '#111827'
        ctx.font = 'bold 18px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
        ctx.textAlign = 'left'
        ctx.textBaseline = 'middle'
        const markerDesc = currentRenderedMarker ? `Marker '${currentRenderedMarker}'` : 'All Words'
        ctx.fillText(`${currentDatasetName} — ${markerDesc} (${items.length.toLocaleString()} words)`, tableLeft, EXPORT_PADDING + 14)

        const headerHeight = EXPORT_HEADER_HEIGHT - 34
        ctx.fillStyle = '#2c3e50'
        ctx.fillRect(tableLeft, titleBottom, tableWidth, headerHeight)

        ctx.fillStyle = '#ffffff'
        ctx.font = '600 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
        ctx.textAlign = 'center'
        for (let col = 0; col < layout.pairColumns; col++) {
            const colLeft = tableLeft + col * EXPORT_PAIR_WIDTH
            ctx.fillText('Word', colLeft + 95, titleBottom + headerHeight / 2)
            ctx.fillText('Count', colLeft + 235, titleBottom + headerHeight / 2)
        }

        const bodyTop = titleBottom + headerHeight
        const pillHeight = Math.max(18, layout.rowHeight - 10)
        const pillTopOffset = (layout.rowHeight - pillHeight) / 2
        const totalRows = layout.totalRows

        for (let startRow = 0; startRow < totalRows; startRow += EXPORT_CHUNK_ROWS) {
            if (token !== activeExportToken) return null

            const endRow = Math.min(startRow + EXPORT_CHUNK_ROWS, totalRows)
            for (let rowIdx = startRow; rowIdx < endRow; rowIdx++) {
                const rowY = bodyTop + rowIdx * layout.rowHeight
                ctx.fillStyle = rowIdx % 2 === 1 ? '#f9fafb' : '#ffffff'
                ctx.fillRect(tableLeft, rowY, tableWidth, layout.rowHeight)

                ctx.strokeStyle = '#e5e7eb'
                ctx.lineWidth = 1
                ctx.beginPath()
                ctx.moveTo(tableLeft, rowY + layout.rowHeight)
                ctx.lineTo(tableLeft + tableWidth, rowY + layout.rowHeight)
                ctx.stroke()

                for (let col = 0; col < layout.pairColumns; col++) {
                    const pair = items[rowIdx * layout.pairColumns + col]
                    if (!pair) continue
                    const [word, count] = pair
                    const colLeft = tableLeft + col * EXPORT_PAIR_WIDTH

                    drawRoundedRect(ctx, colLeft + 10, rowY + pillTopOffset, 172, pillHeight, pillHeight / 2)
                    ctx.fillStyle = '#f3f4f6'
                    ctx.fill()
                    ctx.strokeStyle = '#d1d5db'
                    ctx.stroke()

                    ctx.fillStyle = '#1f2937'
                    ctx.font = '600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
                    ctx.textAlign = 'center'
                    ctx.textBaseline = 'middle'
                    ctx.fillText(fitCanvasText(ctx, String(word), 156), colLeft + 96, rowY + layout.rowHeight / 2)

                    ctx.font = '500 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
                    ctx.fillText(String(count), colLeft + 235, rowY + layout.rowHeight / 2)
                }
            }

            const renderedItems = Math.min(endRow * layout.pairColumns, items.length)
            const percent = Math.round((endRow / totalRows) * 90)
            setProgressBar(
                EXPORT_PROGRESS_IDS,
                true,
                percent,
                `Rendering PNG (${renderedItems.toLocaleString()} / ${items.length.toLocaleString()})...`
            )

            if (endRow < totalRows) {
                await yieldToBrowser()
            }
        }

        if (token !== activeExportToken) return null
        setProgressBar(EXPORT_PROGRESS_IDS, true, 95, 'Encoding PNG image...')
        await yieldToBrowser()
        if (token !== activeExportToken) return null

        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'))
        if (!blob || blob.size === 0) {
            throw new Error('Browser produced an empty PNG image.')
        }
        return blob
    } finally {
        canvas.width = 0
        canvas.height = 0
    }
}

const formatByteSize = (bytes) => {
    if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
    return `${(bytes / 1024).toFixed(1)} KB`
}

const exportTableAsImage = async () => {
    if (currentRenderedItems.length === 0) {
        setExportStatus('No words available to export for the current marker.', true)
        return
    }

    const token = ++activeExportToken
    const suggestedName = buildExportFilename('png')
    // open the native save picker synchronously while user activation is still active
    const { handle, cancelled } = await promptSaveFileHandle(suggestedName, 'PNG Image', 'image/png', 'png')
    if (cancelled || token !== activeExportToken) return

    setExportBusy(true)
    setExportStatus('')
    setProgressBar(EXPORT_PROGRESS_IDS, true, 0, 'Preparing PNG layout...')

    try {
        const layout = computeExportCanvasLayout(currentRenderedItems.length)
        const blob = await renderTableToPngBlob(currentRenderedItems, layout, token)
        if (!blob || token !== activeExportToken) return

        setProgressBar(EXPORT_PROGRESS_IDS, true, 98, 'Saving PNG file...')
        await writeBlobOutput(handle, blob, suggestedName)
        if (token !== activeExportToken) return

        setProgressBar(EXPORT_PROGRESS_IDS, true, 100, 'PNG export complete.')
        setExportStatus(`Saved PNG (${formatByteSize(blob.size)}).`)
    } catch (err) {
        if (token === activeExportToken) {
            setProgressBar(EXPORT_PROGRESS_IDS, false, 0, 'Preparing export...')
            setExportStatus(err && err.message ? err.message : 'Failed to export PNG.', true)
        }
    } finally {
        if (token === activeExportToken) setExportBusy(false)
    }
}

const exportTableAsExcel = async () => {
    if (currentRenderedItems.length === 0) {
        setExportStatus('No words available to export for the current marker.', true)
        return
    }

    const token = ++activeExportToken
    const suggestedName = buildExportFilename('xlsx')
    const { handle, cancelled } = await promptSaveFileHandle(
        suggestedName,
        'Excel Workbook',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'xlsx'
    )
    if (cancelled || token !== activeExportToken) return

    setExportBusy(true)
    setExportStatus('')
    setProgressBar(EXPORT_PROGRESS_IDS, true, 30, 'Generating Excel workbook...')

    try {
        await yieldToBrowser()
        if (token !== activeExportToken) return

        const markerQuery = currentRenderedMarker === null ? 'none' : encodeURIComponent(currentRenderedMarker)
        const response = await fetch(`/export/excel?marker=${markerQuery}`)
        if (!response.ok) {
            let errorMessage = 'Failed to generate Excel file.'
            try {
                const payload = await response.json()
                if (payload && payload.error) errorMessage = payload.error
            } catch (_) {}
            throw new Error(errorMessage)
        }

        setProgressBar(EXPORT_PROGRESS_IDS, true, 75, 'Preparing download...')
        const blob = await response.blob()
        if (token !== activeExportToken) return

        await writeBlobOutput(handle, blob, suggestedName)
        if (token !== activeExportToken) return

        setProgressBar(EXPORT_PROGRESS_IDS, true, 100, 'Excel export complete.')
        setExportStatus(`Saved Excel workbook (${formatByteSize(blob.size)}).`)
    } catch (err) {
        if (token === activeExportToken) {
            setProgressBar(EXPORT_PROGRESS_IDS, false, 0, 'Preparing export...')
            setExportStatus(err && err.message ? err.message : 'Failed to export Excel.', true)
        }
    } finally {
        if (token === activeExportToken) setExportBusy(false)
    }
}

const appendPairCells = (row, pair) => {
    const wordCell = document.createElement('td')
    const countCell = document.createElement('td')
    if (pair) {
        const [word, count] = pair
        const button = document.createElement('button')
        button.type = 'button'
        button.className = 'word-button'
        button.textContent = word
        button.dataset.word = word
        wordCell.appendChild(button)
        countCell.textContent = String(count)
    }
    row.appendChild(wordCell)
    row.appendChild(countCell)
}

const buildTableRow = (leftPair, rightPair) => {
    const row = document.createElement('tr')
    row.appendChild(document.createElement('td'))
    appendPairCells(row, leftPair)
    appendPairCells(row, rightPair)
    return row
}

const renderWordalyzerTable = async (payload) => {
    const token = ++activeRenderToken
    const items = Array.isArray(payload && payload.items) ? payload.items : []
    currentDatasetName = payload && payload.dataset ? payload.dataset : 'dataset'
    currentRenderedMarker = payload && payload.marker ? payload.marker : null
    currentRenderedItems = items

    setProgressBar(TABLE_PROGRESS_IDS, false, 0, 'Rendering words table...')

    let tbody = document.getElementById('tableWordsBody')
    for (let attempt = 0; !tbody && attempt < 20; attempt++) {
        await yieldToBrowser()
        if (token !== activeRenderToken) return
        tbody = document.getElementById('tableWordsBody')
    }
    if (!tbody) return

    tbody.replaceChildren()
    if (items.length === 0) return

    const totalItems = items.length
    const totalRows = Math.ceil(totalItems / 2)
    const startedAt = performance.now()
    let progressShown = false

    for (let startRow = 0; startRow < totalRows; startRow += RENDER_CHUNK_ROWS) {
        if (token !== activeRenderToken) return

        const endRow = Math.min(startRow + RENDER_CHUNK_ROWS, totalRows)
        const fragment = document.createDocumentFragment()
        for (let rowIndex = startRow; rowIndex < endRow; rowIndex++) {
            const leftIdx = rowIndex * 2
            fragment.appendChild(buildTableRow(items[leftIdx], items[leftIdx + 1]))
        }
        tbody.appendChild(fragment)

        const renderedCount = Math.min(endRow * 2, totalItems)
        const remaining = endRow < totalRows
        if (progressShown || (remaining && performance.now() - startedAt >= PROGRESS_SHOW_DELAY_MS)) {
            progressShown = true
            setProgressBar(
                TABLE_PROGRESS_IDS,
                true,
                (renderedCount / totalItems) * 100,
                `Rendering words table (${renderedCount.toLocaleString()} / ${totalItems.toLocaleString()})...`
            )
        }

        if (remaining) {
            await yieldToBrowser()
        }
    }

    if (token !== activeRenderToken) return
    if (progressShown) {
        setProgressBar(TABLE_PROGRESS_IDS, true, 100, `Rendering words table (${totalItems.toLocaleString()} / ${totalItems.toLocaleString()})...`)
        setTimeout(() => {
            if (token === activeRenderToken) {
                setProgressBar(TABLE_PROGRESS_IDS, false, 0, 'Rendering words table...')
            }
        }, 150)
    }
}

window.renderWordalyzerTable = renderWordalyzerTable

document.addEventListener('click', (event) => {
    if (event.target.closest('#btnSaveTable')) {
        openExportModal()
        return
    }
    if (event.target.closest('#btnCloseExportModal') || event.target.id === 'export-modal') {
        closeExportModal()
        return
    }
    if (event.target.closest('#btnExportImage')) {
        exportTableAsImage()
        return
    }
    if (event.target.closest('#btnExportExcel')) {
        exportTableAsExcel()
        return
    }

    const wordButton = event.target.closest('.word-button')
    if (wordButton && wordButton.closest('#tableWordsBody')) {
        window.__wordalyzerPendingWord = {
            word: wordButton.dataset.word || wordButton.textContent,
            marker: currentRenderedMarker,
        }
        const trigger = document.getElementById('timeline-trigger-btn')
        if (trigger) trigger.click()
    }
})

document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
        const modal = document.getElementById('export-modal')
        if (modal && modal.style.display !== 'none') {
            closeExportModal()
        }
    }
})
