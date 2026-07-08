import React, { useEffect, useState } from 'react'
import { Card, Upload, Button, Select, message, Typography, Spin } from 'antd'
import { apiUrl } from '../api'
import { InboxOutlined } from '@ant-design/icons'

const { Dragger } = Upload
const { Title } = Typography

export default function UploadPage() {
  const [tokoId, setTokoId] = useState(null)
  const [fileList, setFileList] = useState([])
  const [stores, setStores] = useState([])
  const [loadingStores, setLoadingStores] = useState(false)
  const [uploading, setUploading] = useState(false)

  useEffect(() => {
    setLoadingStores(true)
    fetch(apiUrl('/api/stores'))
      .then((r) => r.json())
      .then((j) => {
        const data = j.data || []
        setStores(data)
        if (data.length && tokoId === null) {
          setTokoId(data[0].id)
        }
      })
      .catch(() => setStores([]))
      .finally(() => setLoadingStores(false))
  }, [])

  const props = {
    name: 'files',
    multiple: true,
    accept: '.pdf,.zip',
    fileList,
    onChange(info) {
      setFileList(info.fileList)
    },
    beforeUpload() {
      return false
    },
  }

  const handleUpload = async () => {
    if (!fileList.length) {
      message.error('Pilih minimal satu file PDF atau ZIP terlebih dahulu')
      return
    }
    if (!tokoId) {
      message.error('Pilih toko terlebih dahulu')
      return
    }
    const formData = new FormData()
    formData.append('toko_id', tokoId)
    fileList.forEach((file) => {
      if (file.originFileObj) {
        formData.append('files', file.originFileObj)
      }
    })

    setUploading(true)
    try {
      const res = await fetch(apiUrl('/api/upload_pdf'), {
        method: 'POST',
        body: formData,
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.detail || data.message || 'Upload gagal')
      }
      if (data.status === 'ok') {
        message.success('Upload berhasil')
      } else if (data.status === 'partial') {
        message.warning('Sebagian file berhasil diupload. Periksa detail hasil.')
      } else {
        message.error('Upload gagal. Periksa file atau format upload.')
      }
      setFileList([])
    } catch (error) {
      message.error(error.message)
    } finally {
      setUploading(false)
    }
  }

  return (
    <Card title="Upload Resi PDF / ZIP">
      <Title level={5}>Pilih toko</Title>
      {loadingStores ? (
        <Spin />
      ) : (
        <Select
          value={tokoId}
          onChange={setTokoId}
          style={{ width: 240, marginBottom: 16 }}
          options={stores.map((store) => ({ value: store.id, label: store.nama_toko }))}
        />
      )}
      <Dragger {...props} style={{ marginBottom: 16 }}>
        <p className="ant-upload-drag-icon">
          <InboxOutlined />
        </p>
        <p className="ant-upload-text">Klik atau tarik file PDF / ZIP ke sini</p>
        <p className="ant-upload-hint">Upload resi Shopee dalam format PDF atau ZIP berisi PDF.</p>
      </Dragger>
      <Button type="primary" onClick={handleUpload} disabled={!fileList.length} loading={uploading}>
        Upload
      </Button>
    </Card>
  )
}
