import React from 'react';

export interface BadgeProps {
  children: React.ReactNode;
  variant?: 'default' | 'primary' | 'success' | 'warning' | 'error' | 'info';
  size?: 'sm' | 'md' | 'lg';
  rounded?: boolean;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({
  children,
  variant = 'default',
  size = 'md',
  rounded = false,
  className = '',
}) => {
  const variantClasses = {
    default: 'bg-gray-100 text-gray-800',
    primary: 'bg-indigo-100 text-indigo-800',
    success: 'bg-green-100 text-green-800',
    warning: 'bg-yellow-100 text-yellow-800',
    error: 'bg-red-100 text-red-800',
    info: 'bg-blue-100 text-blue-800',
  };

  const sizeClasses = {
    sm: 'px-2 py-0.5 text-xs',
    md: 'px-2.5 py-0.5 text-sm',
    lg: 'px-3 py-1 text-base',
  };

  return (
    <span
      className={`
        inline-flex items-center font-medium
        ${variantClasses[variant]}
        ${sizeClasses[size]}
        ${rounded ? 'rounded-full' : 'rounded'}
        ${className}
      `}
    >
      {children}
    </span>
  );
};

export interface StatusBadgeProps {
  status: 'active' | 'inactive' | 'pending' | 'error';
  showDot?: boolean;
  className?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  showDot = true,
  className = '',
}) => {
  const statusConfig = {
    active: {
      label: 'Active',
      variant: 'success' as const,
      dotColor: 'bg-green-500',
    },
    inactive: {
      label: 'Inactive',
      variant: 'default' as const,
      dotColor: 'bg-gray-500',
    },
    pending: {
      label: 'Pending',
      variant: 'warning' as const,
      dotColor: 'bg-yellow-500',
    },
    error: {
      label: 'Error',
      variant: 'error' as const,
      dotColor: 'bg-red-500',
    },
  };

  const config = statusConfig[status];

  return (
    <Badge variant={config.variant} className={className}>
      {showDot && (
        <span
          className={`w-2 h-2 rounded-full mr-1.5 ${config.dotColor}`}
          aria-hidden="true"
        />
      )}
      {config.label}
    </Badge>
  );
};

export default Badge;
