import React from 'react'
import { Layout, Menu } from 'antd'
import { UploadOutlined, DatabaseOutlined, ShopOutlined, AppstoreOutlined } from '@ant-design/icons'
import Stores from './pages/Stores'
import UploadPage from './pages/Upload'
import Orders from './pages/Orders'
import Review from './pages/Review'
import Reports from './pages/Reports'
import Products from './pages/Products'
import Settings from './pages/Settings'

const { Header, Content, Sider } = Layout

export default function App() {
  const [selectedPage, setSelectedPage] = React.useState('stores')

  let pageContent = <Stores />
  if (selectedPage === 'upload') pageContent = <UploadPage />
  if (selectedPage === 'products') pageContent = <Products />
  if (selectedPage === 'orders') pageContent = <Orders />
  if (selectedPage === 'review') pageContent = <Review />
  if (selectedPage === 'reports') pageContent = <Reports />
  if (selectedPage === 'settings') pageContent = <Settings />

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={220} style={{ background: '#001529' }}>
        <div style={{ height: 48, margin: 16, color: '#fff', fontSize: 18 }}>Resi Manager</div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selectedPage]}
          onClick={(item) => setSelectedPage(item.key)}
          items={[
            { key: 'stores', icon: <ShopOutlined />, label: 'Kelola Toko' },
            { key: 'upload', icon: <UploadOutlined />, label: 'Upload Resi' },
            { key: 'products', icon: <AppstoreOutlined />, label: 'Kelola Produk' },
            { key: 'orders', icon: <DatabaseOutlined />, label: 'Daftar Pesanan' },
            { key: 'review', icon: <DatabaseOutlined />, label: 'Review OCR' },
            { key: 'reports', icon: <DatabaseOutlined />, label: 'Laporan' },
            { key: 'settings', icon: <DatabaseOutlined />, label: 'Pengaturan' },
          ]}
        />
      </Sider>
      <Layout>
        <Header style={{ color: '#fff', paddingLeft: 24 }}>Shopee Resi Manager</Header>
        <Content style={{ padding: 24 }}>{pageContent}</Content>
      </Layout>
    </Layout>
  )
}
