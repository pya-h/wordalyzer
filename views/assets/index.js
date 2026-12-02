const RENDER_CHUNK_ROWS = 40
const PROGRESS_SHOW_DELAY_MS = 100

let activeRenderToken = 0
let currentRenderedMarker = '#'

// yields to the browser macrotask queue so large dom batches keep the ui responsive
const yieldToBrowser = () => new Promise(resolve => setTimeout(resolve, 0))

const capture = () => {
    const captureElement = document.getElementById('tableWords')
    if (!captureElement) return
    html2canvas(captureElement)
        .then(canvas => {
            canvas.style.display = 'none'
            document.body.appendChild(canvas)
            return canvas
        })
        .then(canvas => {
            const image = canvas.toDataURL('image/png').replace('image/png', 'image/octet-stream')
            const a = document.createElement('a')
            a.setAttribute('download', 'words-table.png')
            a.setAttribute('href', image)
            a.click()
            canvas.remove()
        })
}

const getProgressElements = () => ({
    wrapper: document.getElementById('table-progress-wrapper'),
    label: document.getElementById('table-progress-label'),
    percent: document.getElementById('table-progress-percent'),
    fill: document.getElementById('table-progress-fill'),
})

const hideProgressBar = () => {
    const { wrapper, fill, percent, label } = getProgressElements()
    if (!wrapper) return
    wrapper.style.display = 'none'
    if (fill) fill.style.width = '0%'
    if (percent) percent.textContent = '0%'
    if (label) label.textContent = 'Rendering words table...'
}

const updateProgressBar = (renderedCount, totalCount) => {
    const { wrapper, label, percent, fill } = getProgressElements()
    if (!wrapper) return
    const ratio = totalCount > 0 ? Math.min(100, Math.round((renderedCount / totalCount) * 100)) : 100
    wrapper.style.display = 'block'
    if (fill) fill.style.width = `${ratio}%`
    if (percent) percent.textContent = `${ratio}%`
    if (label) {
        label.textContent = `Rendering words table (${renderedCount.toLocaleString()} / ${totalCount.toLocaleString()})...`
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
    currentRenderedMarker = payload && payload.marker ? payload.marker : null

    hideProgressBar()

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
            updateProgressBar(renderedCount, totalItems)
        }

        if (remaining) {
            await yieldToBrowser()
        }
    }

    if (token !== activeRenderToken) return
    if (progressShown) {
        updateProgressBar(totalItems, totalItems)
        setTimeout(() => {
            if (token === activeRenderToken) hideProgressBar()
        }, 150)
    }
}

window.renderWordalyzerTable = renderWordalyzerTable

document.addEventListener('click', (event) => {
    if (event.target.closest('#btnSaveTable')) {
        capture()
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
