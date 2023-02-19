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

document.addEventListener('click', (event) => {
    if (event.target.closest('#btnSaveTable')) {
        capture()
    }
})
