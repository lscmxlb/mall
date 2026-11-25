import React from 'react';
import { mediaApi } from '../../services/mediaApi';
import ChannelProducts from './ChannelProducts';

const DouyinProducts: React.FC = () => (
  <ChannelProducts
    label="抖音"
    permissionPrefix="media:douyin"
    api={{
      listings: mediaApi.douyinListings,
      sync: mediaApi.douyinSync,
      onSale: mediaApi.douyinOnSale,
      offSale: mediaApi.douyinOffSale,
    }}
  />
);

export default DouyinProducts;