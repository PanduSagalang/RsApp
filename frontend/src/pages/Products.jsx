import React, { useEffect, useState } from 'react'
import { Card, Table, Button, Modal, Form, Input, InputNumber, Space, Select, message, Spin } from 'antd'
import { apiUrl } from '../api'

const { confirm } = Modal

export default function Products() {
  const [data, setData] = useState([])
  const [stores, setStores] = useState([])
  const [selectedStore, setSelectedStore] = useState(null)
  const [loading, setLoading] = useState(false)
  const [loadingStores, setLoadingStores] = useState(false)
  const [modalVisible, setModalVisible] = useState(false)
  const [editingProduct, setEditingProduct] = useState(null)
  const [saving, setSaving] = useState(false)
  const [form] = Form.useForm()

  const fetchStores = () => {
    setLoadingStores(true)
    fetch(apiUrl('/api/stores'))
      .then((r) => r.json())
      .then((j) => {
        const storeData = j.data || []
        setStores(storeData)
        if (storeData.length && selectedStore === null) {
          setSelectedStore(storeData[0].id)
        }
      })
      .catch(() => setStores([]))
      .finally(() => setLoadingStores(false))
  }

  const fetchProducts = () => {
    if (!selectedStore) {
      setData([])
      return
    }
    setLoading(true)
    fetch(apiUrl(`/api/produk?toko_id=${selectedStore}`))
      .then((r) => r.json())
      .then((j) => setData(j.data || []))
      .catch(() => setData([]))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchStores()
  }, [])

  useEffect(() => {
    fetchProducts()
  }, [selectedStore])

  const openCreateModal = () => {
    setEditingProduct(null)
    form.resetFields()
    setModalVisible(true)
  }

  const openEditModal = (record) => {
    setEditingProduct(record)
    form.setFieldsValue({
      nama_produk: record.nama_produk,
      variasi: record.variasi,
      harga_beli: record.harga_beli,
      harga_jual: record.harga_jual,
      biaya_admin_persen: record.biaya_admin_persen,
      ppn_persen: record.ppn_persen,
    })
    setModalVisible(true)
  }

  const handleCancel = () => {
    setModalVisible(false)
    setEditingProduct(null)
    form.resetFields()
  }

  const handleSave = async () => {
    try {
      const values = await form.validateFields()
      setSaving(true)
      const url = editingProduct ? apiUrl(`/api/produk/${editingProduct.id}`) : apiUrl('/api/produk')
      const method = editingProduct ? 'PUT' : 'POST'
      const payload = editingProduct ? values : { ...values, toko_id: selectedStore }
      const response = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || result.message || 'Gagal menyimpan produk')
      }
      message.success(editingProduct ? 'Produk berhasil diperbarui' : 'Produk berhasil ditambahkan')
      handleCancel()
      fetchProducts()
    } catch (error) {
      message.error(error.message)
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = (record) => {
    confirm({
      title: 'Hapus produk ini?',
      content: `Produk ${record.nama_produk} akan dihapus.`,
      okText: 'Hapus',
      okType: 'danger',
      cancelText: 'Batal',
      onOk: async () => {
        try {
          const response = await fetch(apiUrl(`/api/produk/${record.id}`), { method: 'DELETE' })
          const result = await response.json()
          if (!response.ok) {
            throw new Error(result.detail || result.message || 'Gagal menghapus produk')
          }
          message.success(result.message || 'Produk berhasil dihapus')
          fetchProducts()
        } catch (error) {
          message.error(error.message)
        }
      },
    })
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id' },
    { title: 'Nama Produk', dataIndex: 'nama_produk', key: 'nama_produk' },
    { title: 'Variasi', dataIndex: 'variasi', key: 'variasi' },
    { title: 'Harga Beli', dataIndex: 'harga_beli', key: 'harga_beli' },
    { title: 'Harga Jual', dataIndex: 'harga_jual', key: 'harga_jual' },
    { title: 'Admin %', dataIndex: 'biaya_admin_persen', key: 'biaya_admin_persen' },
    { title: 'PPN %', dataIndex: 'ppn_persen', key: 'ppn_persen' },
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
    <Card title="Kelola Produk" extra={<Button type="primary" onClick={openCreateModal}>Tambah Produk</Button>}>
      <Space direction="vertical" style={{ width: '100%', marginBottom: 16 }}>
        {loadingStores ? (
          <Spin />
        ) : (
          <Select
            value={selectedStore}
            onChange={setSelectedStore}
            style={{ width: 300 }}
            options={stores.map((store) => ({ value: store.id, label: store.nama_toko }))}
          />
        )}
      </Space>
      <Table dataSource={data} columns={columns} rowKey="id" loading={loading} />
      <Modal
        open={modalVisible}
        title={editingProduct ? 'Edit Produk' : 'Tambah Produk'}
        onCancel={handleCancel}
        onOk={handleSave}
        confirmLoading={saving}
      >
        <Form form={form} layout="vertical">
          <Form.Item
            label="Nama Produk"
            name="nama_produk"
            rules={[{ required: true, message: 'Nama produk wajib diisi' }]}
          >
            <Input placeholder="Masukkan nama produk" />
          </Form.Item>
          <Form.Item label="Variasi" name="variasi">
            <Input placeholder="Masukkan variasi (opsional)" />
          </Form.Item>
          <Form.Item label="Harga Beli" name="harga_beli">
            <InputNumber style={{ width: '100%' }} min={0} />
          </Form.Item>
          <Form.Item label="Harga Jual" name="harga_jual">
            <InputNumber style={{ width: '100%' }} min={0} />
          </Form.Item>
          <Form.Item label="Biaya Admin (%)" name="biaya_admin_persen">
            <InputNumber style={{ width: '100%' }} min={0} max={100} />
          </Form.Item>
          <Form.Item label="PPN (%)" name="ppn_persen">
            <InputNumber style={{ width: '100%' }} min={0} max={100} />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
