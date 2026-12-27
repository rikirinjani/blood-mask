USE `synthetic`;
CREATE TABLE `t` (`b` blob) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (X'6162'),(_binary'ab'),('ab'),(0x6162);
