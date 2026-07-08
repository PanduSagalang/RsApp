import React, { useEffect, useState } from 'react'
import { Table, Card, Button, Modal, Form, Input, Space, message } from 'antd'
import { apiUrl } from '../api'

const { confirm } = Modal

export default function Stores() {
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(false)
  const [modalVisible, setModalVisible] = useState(false)
  const [editingStore, setEditingStore] = useState(null)
  const [saving, setSaving] = useState(false)
  const [form] = Form.useForm()

  const fetchStores = () => {
    setLoading(true)
    fetch(apiUrl('/api/stores'))
      .then((r) => r.json())
      .then((j) => setData(j.data || []))
      .catch(() => setData([]))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchStores()
  }, [])

  const openCreateModal = () => {
    setEditingStore(null)
    form.resetFields()
    setModalVisible(true)
  }

  const openEditModal = (record) => {
    setEditingStore(record)
    form.setFieldsValue({ nama_toko: record.nama_toko })
    setModalVisible(true)
  }

  const handleDelete = (record) => {
    confirm({
      title: 'Hapus toko ini? ',
      content: `Toko ${record.nama_toko} akan dihapus jika tidak ada data terkait.`,
      okText: 'Hapus',
      okType: 'danger',
      cancelText: 'Batal',
      onOk: async () => {
        try {
          const response = await fetch(apiUrl(`/api/stores/${record.id}`), { method: 'DELETE' })
          const result = await response.json()
          if (!response.ok) {
            throw new Error(result.detail || result.message || 'Gagal menghapus toko')
          }
          message.success(result.message || 'Toko berhasil dihapus')
          fetchStores()
        } catch (error) {
          message.error(error.message)
        }
      },
    })
  }

  const handleCancel = () => {
    setModalVisible(false)
    setEditingStore(null)
    form.resetFields()
  }

  const handleSave = async () => {
    try {
      const values = await form.validateFields()
      setSaving(true)
      const url = editingStore ? apiUrl(`/api/stores/${editingStore.id}`) : apiUrl('/api/stores')
      const method = editingStore ? 'PUT' : 'POST'
      const response = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(values),
      })
      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || result.message || 'Gagal menyimpan data toko')
      }
      message.success(editingStore ? 'Toko berhasil diperbarui' : 'Toko berhasil ditambahkan')
      handleCancel()
      fetchStores()
    } catch (error) {
      message.error(error.message)
    } finally {
      setSaving(false)
    }
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id' },
    { title: 'Nama Toko', dataIndex: 'nama_toko', key: 'nama_toko' },
    {
      title: 'Aksi',
      key: 'aksi',
      render: (_, record) => (
        <Space>
          <Button type="link" onClick={() => openEditModal(record)}>
            Edit
          </Button>
          <Button type="link" danger onClick={() => handleDelete(record)}>
            Hapus
          </Button>
        </Space>
      ),
    },
  ]

  return (
    <Card title="Kelola Toko" extra={<Button type="primary" onClick={openCreateModal}>Tambah Toko</Button>}>
      <Table dataSource={data} columns={columns} rowKey="id" loading={loading} />
      <Modal
        open={modalVisible}
        title={editingStore ? 'Edit Toko' : 'Tambah Toko'}
        onCancel={handleCancel}
        onOk={handleSave}
        confirmLoading={saving}
      >
        <Form form={form} layout="vertical">
          <Form.Item
            label="Nama Toko"
            name="nama_toko"
            rules={[{ required: true, message: 'Nama toko wajib diisi' }]}
          >
            <Input placeholder="Masukkan nama toko" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
