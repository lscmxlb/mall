import React from 'react';
import { mediaApi } from '../../services/mediaApi';
import ChannelProducts from './ChannelProducts';

const XiaohongshuProducts: React.FC = () => (
  <ChannelProducts
    label="小红书"
    permissionPrefix="media:xiaohongshu"
    api={{
      listings: mediaApi.xiaohongshuListings,
      sync: mediaApi.xiaohongshuSync,
      onSale: mediaApi.xiaohongshuOnSale,
      offSale: mediaApi.xiaohongshuOffSale,
    }}
  />
);

export default XiaohongshuProducts;