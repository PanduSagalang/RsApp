import React, { useEffect, useState } from 'react'
import { Card, Form, InputNumber, Button, message, Spin } from 'antd'
import { apiUrl } from '../api'

export default function Settings() {
  const [form] = Form.useForm()
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setLoading(true)
    fetch(apiUrl('/api/settings'))
      .then((r) => r.json())
      .then((j) => {
        const data = j.data || {}
        form.setFieldsValue({
          retensi_pdf_hari: data.retensi_pdf_hari ?? 30,
        })
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [form])

  const handleSave = async () => {
    try {
      const values = await form.validateFields()
      setSaving(true)
      const response = await fetch(apiUrl('/api/settings'), {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(values),
      })
      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || result.message || 'Gagal menyimpan pengaturan')
      }
      message.success('Pengaturan berhasil disimpan')
    } catch (error) {
      message.error(error.message)
    } finally {
      setSaving(false)
    }
  }

  const handleCleanup = async () => {
    try {
      setSaving(true)
      const response = await fetch(apiUrl('/api/cleanup'),{
        method: 'POST',
      })
      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || result.message || 'Gagal membersihkan file PDF lama')
      }
      message.success(`Cleanup selesai. ${result.data.deleted_files.length} file dihapus.`)
    } catch (error) {
      message.error(error.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card title="Pengaturan">
      <Spin spinning={loading}>
        <Form form={form} layout="vertical">
          <Form.Item
            label="Retensi file PDF (hari)"
            name="retensi_pdf_hari"
            rules={[{ required: true, message: 'Masukkan jumlah hari retensi' }]}
          >
            <InputNumber min={1} style={{ width: '240px' }} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" onClick={handleSave} loading={saving} style={{ marginRight: 12 }}>
              Simpan Pengaturan
            </Button>
            <Button onClick={handleCleanup} loading={saving} danger>
              Cleanup PDF Lama
            </Button>
          </Form.Item>
        </Form>
      </Spin>
    </Card>
  )
}
