import axios from 'axios'
import { ElMessage } from 'element-plus'

function filenameFromDisposition(disposition, fallback) {
  if (!disposition) return fallback
  const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (utf8Match) return decodeURIComponent(utf8Match[1])
  const match = disposition.match(/filename="?([^"]+)"?/i)
  return match ? decodeURIComponent(match[1]) : fallback
}

export async function downloadFile(url, fallbackName = 'download.xlsx') {
  try {
    const token = localStorage.getItem('token')
    const response = await axios.get(url, {
      responseType: 'blob',
      headers: token ? { Authorization: `Bearer ${token}` } : {}
    })
    const blobUrl = URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = blobUrl
    link.download = filenameFromDisposition(response.headers['content-disposition'], fallbackName)
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(blobUrl)
  } catch (error) {
    ElMessage.error(error.response?.data?.message || error.message || '导出失败')
  }
}
