import React, { useEffect, useState } from 'react'
import { apiUrl } from '../api'
import { Card, Table, Tag, Typography, Input, Checkbox, Select, Space, Spin, Button, Modal, Form, Row, Col, InputNumber, message } from 'antd'
import { MinusCircleOutlined, PlusOutlined } from '@ant-design/icons'
import PdfPreviewButton from '../components/PdfPreviewButton'

const { Title } = Typography
const { Search } = Input

export default function Orders() {
  const [form] = Form.useForm()
  const [data, setData] = useState([])
  const [searchQuery, setSearchQuery] = useState('')
  const [reviewOnly, setReviewOnly] = useState(false)
  const [storeId, setStoreId] = useState(null)
  const [stores, setStores] = useState([])
  const [loading, setLoading] = useState(false)
  const [loadingStores, setLoadingStores] = useState(false)

  const [isModalVisible, setIsModalVisible] = useState(false)
  const [editingOrder, setEditingOrder] = useState(null)
  const [saving, setSaving] = useState(false)

  const [returnModalVisible, setReturnModalVisible] = useState(false)
  const [currentReturnOrder, setCurrentReturnOrder] = useState(null)
  const [returnList, setReturnList] = useState([])
  const [returnLoading, setReturnLoading] = useState(false)
  const [returnSubmitting, setReturnSubmitting] = useState(false)
  const [returnForm] = Form.useForm()
  const [editingReturnId, setEditingReturnId] = useState(null)

  const [orderDetail, setOrderDetail] = useState(null)
  const [lastDeletedReturn, setLastDeletedReturn] = useState(null)

  useEffect(() => {
    setLoadingStores(true)
    fetch(apiUrl('/api/stores'))
      .then((r) => r.json())
      .then((j) => {
        const storeData = j.data || []
        setStores(storeData)
        if (storeData.length && storeId === null) {
          setStoreId(storeData[0].id)
        }
      })
      .catch(() => setStores([]))
      .finally(() => setLoadingStores(false))
  }, [storeId])

  const fetchOrders = () => {
    const params = new URLSearchParams()
    if (searchQuery) params.append('q', searchQuery)
    if (storeId !== null) params.append('toko_id', storeId)
    if (reviewOnly) params.append('review_only', 'true')

    setLoading(true)
    fetch(apiUrl(`/api/pesanan?${params.toString()}`))
      .then((r) => r.json())
      .then((j) => setData(j.data || []))
      .catch(() => setData([]))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchOrders()
  }, [searchQuery, reviewOnly, storeId])

  const fetchOrderDetail = async (pesananId) => {
    try {
      const resp = await fetch(apiUrl(`/api/pesanan/${pesananId}`))
      const j = await resp.json()
      if (!resp.ok) throw new Error(j.detail || j.message || 'Gagal mengambil detail pesanan')
      setOrderDetail(j.data || null)

      if (j.data && j.data.products) {
        form.setFieldsValue({
          products: j.data.products.map((p) => ({
            id: p.id,
            nama_produk_raw: p.nama_produk_raw,
            variasi_raw: p.variasi_raw,
            qty: p.qty,
          })),
        })
      }
    } catch (err) {
      message.error(err.message)
      setOrderDetail(null)
    }
  }

  const handleEdit = (record) => {
    fetchOrderDetail(record.id)
    setEditingOrder(record)
    form.setFieldsValue({
      no_resi: record.no_resi,
      no_pesanan: record.no_pesanan,
      penerima_nama: record.penerima_nama,
      penerima_alamat: record.penerima_alamat,
      pengirim: record.pengirim,
      tanggal_pesanan: record.tanggal_pesanan,
      perlu_review: record.perlu_review,
      products: (record.products || []).map((product) => ({
        id: product.id,
        nama_produk_raw: product.nama_produk_raw,
        variasi_raw: product.variasi_raw,
        qty: product.qty,
      })),
    })
    setIsModalVisible(true)
  }

  const handleModalCancel = () => {
    setIsModalVisible(false)
    setEditingOrder(null)
    form.resetFields()
  }

  const handleSave = async () => {
    try {
      const values = await form.validateFields()
      if (!editingOrder) return

      setSaving(true)
      const payload = {
        ...values,
        products: values.products || [],
      }

      const response = await fetch(apiUrl(`/api/pesanan/${editingOrder.id}`), {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })

      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || result.message || 'Gagal menyimpan perubahan')
      }

      message.success(result.message || 'Perubahan tersimpan')
      handleModalCancel()
      fetchOrders()
    } catch (error) {
      message.error(error.message)
    } finally {
      setSaving(false)
    }
  }

  const fetchReturns = async (pesananId) => {
    setReturnLoading(true)
    try {
      const resp = await fetch(apiUrl(`/api/pesanan/${pesananId}/retur`))
      const j = await resp.json()
      if (!resp.ok) throw new Error(j.detail || j.message || 'Gagal mengambil retur')
      setReturnList(j.data || [])
    } catch (err) {
      message.error(err.message)
      setReturnList([])
    } finally {
      setReturnLoading(false)
    }
  }

  const openReturnModal = (record) => {
    setCurrentReturnOrder(record.id)
    setReturnModalVisible(true)
    setEditingReturnId(null)
    fetchReturns(record.id)
  }

  const expandedRowRender = (record) => {
    const productColumns = [
      { title: 'Nama Produk', dataIndex: 'nama_produk_raw', key: 'nama_produk_raw' },
      { title: 'Variasi', dataIndex: 'variasi_raw', key: 'variasi_raw' },
      { title: 'Qty', dataIndex: 'qty', key: 'qty' },
    ]

    return (
      <div>
        <Table columns={productColumns} dataSource={record.products} rowKey="id" pagination={false} />
        <div style={{ marginTop: 12, display: 'flex', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <strong>Total Beli:</strong> Rp{' '}
            {(record.total_harga_beli || 0).toLocaleString('id-ID', {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </div>
          <div>
            <strong>Total Jual:</strong> Rp{' '}
            {(record.total_harga_jual || 0).toLocaleString('id-ID', {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </div>
          <div>
            <strong>Total Retur:</strong> Rp{' '}
            {(record.total_retur || 0).toLocaleString('id-ID', {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </div>
          <div>
            <strong>Laba Bersih:</strong> Rp{' '}
            {(record.laba_bersih || 0).toLocaleString('id-ID', {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </div>
        </div>
      </div>
    )
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id' },
    { title: 'Toko', dataIndex: 'toko_nama', key: 'toko_nama' },
    { title: 'No. Resi', dataIndex: 'no_resi', key: 'no_resi' },
    { title: 'No. Pesanan', dataIndex: 'no_pesanan', key: 'no_pesanan' },
    { title: 'Penerima', dataIndex: 'penerima_nama', key: 'penerima_nama' },
    { title: 'Pengirim', dataIndex: 'pengirim', key: 'pengirim' },
    { title: 'Tanggal', dataIndex: 'tanggal_pesanan', key: 'tanggal_pesanan' },
    {
      title: 'Total Jual',
      dataIndex: 'total_harga_jual',
      key: 'total_harga_jual',
      render: (value) =>
        `Rp ${value?.toLocaleString('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) || '0.00'}`,
    },
    {
      title: 'Total Retur',
      dataIndex: 'total_retur',
      key: 'total_retur',
      render: (value) =>
        `Rp ${value?.toLocaleString('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) || '0.00'}`,
    },
    {
      title: 'Laba Bersih',
      dataIndex: 'laba_bersih',
      key: 'laba_bersih',
      render: (value) =>
        `Rp ${value?.toLocaleString('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) || '0.00'}`,
    },
    {
      title: 'Status',
      dataIndex: 'perlu_review',
      key: 'perlu_review',
      render: (value) => (value ? <Tag color="orange">Review</Tag> : <Tag color="green">OK</Tag>),
    },
    {
      title: 'Aksi',
      key: 'aksi',
      render: (_, record) => (
        <Space>
          <Button type="link" onClick={() => window.open(`/api/pesanan/${record.id}/nota`, '_blank')}>
            Nota
          </Button>
          <Button type="link" onClick={() => handleEdit(record)}>
            Edit
          </Button>
          <Button type="link" onClick={() => openReturnModal(record)}>
            Retur
          </Button>
          <PdfPreviewButton pesananId={record.id} disabled={!record.id} />
        </Space>
      ),
    },
  ]

  return (
    <Card title="Daftar Pesanan">
      <Title level={5}>Pesanan hasil ekstraksi</Title>

      <Space direction="vertical" style={{ width: '100%', marginBottom: 16 }}>
        <Search
          placeholder="Cari no resi, no pesanan, penerima, pengirim"
          enterButton="Cari"
          allowClear
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          onSearch={setSearchQuery}
        />

        <Space wrap>
          <Checkbox checked={reviewOnly} onChange={(e) => setReviewOnly(e.target.checked)}>
            Hanya perlu review
          </Checkbox>

          {loadingStores ? (
            <Spin />
          ) : (
            <Select
              value={storeId}
              onChange={setStoreId}
              style={{ minWidth: 200 }}
              options={stores.map((store) => ({ value: store.id, label: store.nama_toko }))}
            />
          )}
        </Space>
      </Space>

      <Table
        loading={loading}
        dataSource={data}
        columns={columns}
        rowKey="id"
        pagination={{ pageSize: 10 }}
        expandable={{ expandedRowRender }}
      />

      <Modal
        open={returnModalVisible}
        title={currentReturnOrder ? `Retur Pesanan #${currentReturnOrder}` : 'Retur'}
        okText="Tambah Retur"
        cancelText="Tutup"
        onCancel={() => {
          setReturnModalVisible(false)
          setCurrentReturnOrder(null)
          setReturnList([])
          setEditingReturnId(null)
          returnForm.resetFields()
        }}
        onOk={async () => {
          try {
            const values = await returnForm.validateFields()
            if (!currentReturnOrder) return

            setReturnSubmitting(true)

            let resp
            if (editingReturnId) {
              resp = await fetch(apiUrl(`/api/pesanan/${currentReturnOrder}/retur/${editingReturnId}`), {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(values),
              })
            } else {
              resp = await fetch(apiUrl(`/api/pesanan/${currentReturnOrder}/retur`), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(values),
              })
            }

            const j = await resp.json()
            if (!resp.ok) throw new Error(j.detail || j.message || 'Gagal menyimpan retur')

            message.success('Retur tersimpan')

            fetchReturns(currentReturnOrder)
            fetchOrders()
            fetchOrderDetail(currentReturnOrder)

            returnForm.resetFields()
            setEditingReturnId(null)
          } catch (err) {
            message.error(err.message)
          } finally {
            setReturnSubmitting(false)
          }
        }}
        confirmLoading={returnSubmitting}
        width={720}
      >
        <Form form={returnForm} layout="vertical">
          <Form.Item name="alasan" label="Alasan Retur">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item
            name="jumlah_potongan"
            label="Jumlah Potongan (Rp)"
            rules={[{ required: true, message: 'Masukkan jumlah potongan' }]}
          >
            <InputNumber style={{ width: '100%' }} min={0} />
          </Form.Item>
        </Form>

        <div style={{ marginTop: 12 }}>
          <h4>Daftar Retur</h4>
          {returnLoading ? (
            <Spin />
          ) : (
            <div>
              {returnList.length === 0 ? (
                <div>Tidak ada retur</div>
              ) : (
                returnList.map((r) => (
                  <div
                    key={r.id}
                    style={{
                      padding: 8,
                      borderBottom: '1px solid #f0f0f0',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                    }}
                  >
                    <div>
                      <div>
                        <strong>Jumlah:</strong> Rp{' '}
                        {Number(r.jumlah_potongan || 0).toLocaleString('id-ID', {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        })}
                      </div>
                      <div>
                        <strong>Alasan:</strong> {r.alasan || '-'}
                      </div>
                      <div>
                        <small>{r.tanggal_retur || '-'}</small>
                      </div>
                    </div>

                    <div>
                      <Button
                        size="small"
                        onClick={() => {
                          setEditingReturnId(r.id)
                          returnForm.setFieldsValue({
                            alasan: r.alasan,
                            jumlah_potongan: r.jumlah_potongan,
                          })
                        }}
                      >
                        Edit
                      </Button>

                      <Button
                        size="small"
                        danger
                        style={{ marginLeft: 8 }}
                        onClick={() => {
                          Modal.confirm({
                            title: 'Konfirmasi Hapus',
                            content: 'Yakin ingin menghapus retur ini?',
                            onOk: async () => {
                              try {
                                const resp = await fetch(
                                  apiUrl(`/api/pesanan/${currentReturnOrder}/retur/${r.id}`),
                                  { method: 'DELETE' }
                                )
                                if (!resp.ok) throw new Error('Gagal menghapus retur')

                                setLastDeletedReturn({ pesananId: currentReturnOrder, data: r })

                                fetchReturns(currentReturnOrder)
                                fetchOrders()
                                fetchOrderDetail(currentReturnOrder)

                                const key = `retur-${Date.now()}`
                                message.open({
                                  content: 'Retur dihapus',
                                  key,
                                  duration: 6,
                                  btn: (
                                    <Button
                                      type="link"
                                      onClick={async () => {
                                        try {
                                          const payload = {
                                            alasan: r.alasan,
                                            jumlah_potongan: r.jumlah_potongan,
                                          }
                                          const createResp = await fetch(apiUrl(`/api/pesanan/${currentReturnOrder}/retur`), {
                                            method: 'POST',
                                            headers: { 'Content-Type': 'application/json' },
                                            body: JSON.stringify(payload),
                                          })

                                          if (!createResp.ok) throw new Error('Gagal undo')

                                          message.success('Retur dipulihkan')
                                          fetchReturns(currentReturnOrder)
                                          fetchOrders()
                                          fetchOrderDetail(currentReturnOrder)
                                          message.destroy(key)
                                          setLastDeletedReturn(null)
                                        } catch (err) {
                                          message.error(err.message || 'Undo gagal')
                                        }
                                      }}
                                    >
                                      Undo
                                    </Button>
                                  ),
                                })
                              } catch (err) {
                                message.error(err.message || 'Gagal menghapus retur')
                              }
                            },
                          })
                        }}
                      >
                        Hapus
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </Modal>

      <Modal
        open={isModalVisible}
        title="Edit Pesanan"
        okText="Simpan"
        cancelText="Batal"
        onCancel={handleModalCancel}
        onOk={handleSave}
        confirmLoading={saving}
        width={800}
      >
        {orderDetail && (
          <div style={{ marginBottom: 12, padding: 12, background: '#fafafa', borderRadius: 6 }}>
            <h4>Ringkasan Finansial</h4>
            <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
              <div>
                <strong>Total Harga Jual:</strong> Rp{' '}
                {(orderDetail.total_harga_jual || 0).toLocaleString('id-ID', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
              <div>
                <strong>Total Harga Beli:</strong> Rp{' '}
                {(orderDetail.total_harga_beli || 0).toLocaleString('id-ID', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
              <div>
                <strong>Total Admin:</strong> Rp{' '}
                {(orderDetail.total_admin || 0).toLocaleString('id-ID', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
              <div>
                <strong>Total PPN:</strong> Rp{' '}
                {(orderDetail.total_ppn || 0).toLocaleString('id-ID', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
              <div>
                <strong>Total Retur:</strong> Rp{' '}
                {(orderDetail.total_retur || 0).toLocaleString('id-ID', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
              <div>
                <strong>Laba Bersih:</strong> Rp{' '}
                {(orderDetail.laba_bersih || 0).toLocaleString('id-ID', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
            </div>
          </div>
        )}

        <Form form={form} layout="vertical">
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="No. Resi" name="no_resi">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="No. Pesanan" name="no_pesanan">
                <Input />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="Penerima" name="penerima_nama">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Pengirim" name="pengirim">
                <Input />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item label="Alamat Penerima" name="penerima_alamat">
            <Input.TextArea rows={3} />
          </Form.Item>

          <Row gutter={16}>
            <Col span={8}>
              <Form.Item label="Berat (gram)" name="berat_gram">
                <InputNumber style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item label="Tanggal Pesanan" name="tanggal_pesanan">
                <Input placeholder="YYYY-MM-DD" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item label="Perlu Review" name="perlu_review" valuePropName="checked">
                <Checkbox />
              </Form.Item>
            </Col>
          </Row>

          <Form.List name="products">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...restField }) => (
                  <Row gutter={16} key={key} style={{ marginBottom: 12, alignItems: 'flex-end' }}>
                    <Form.Item {...restField} name={[name, 'id']} hidden>
                      <Input />
                    </Form.Item>

                    <Col span={10}>
                      <Form.Item {...restField} name={[name, 'nama_produk_raw']} label="Nama Produk">
                        <Input />
                      </Form.Item>
                    </Col>

                    <Col span={8}>
                      <Form.Item {...restField} name={[name, 'variasi_raw']} label="Variasi">
                        <Input />
                      </Form.Item>
                    </Col>

                    <Col span={4}>
                      <Form.Item {...restField} name={[name, 'qty']} label="Qty">
                        <InputNumber min={1} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>

                    <Col span={2}>
                      <Button type="text" danger icon={<MinusCircleOutlined />} onClick={() => remove(name)} />
                    </Col>
                  </Row>
                ))}

                <Form.Item>
                  <Button type="dashed" block icon={<PlusOutlined />} onClick={() => add()}>
                    Tambah Item Produk
                  </Button>
                </Form.Item>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>
    </Card>
  )
}

