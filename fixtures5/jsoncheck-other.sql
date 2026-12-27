USE `synthetic`;
CREATE TABLE `t` (`doc` longtext COLLATE utf8mb4_bin, `other` longtext COLLATE utf8mb4_bin CHECK (json_valid(`doc`))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES ('{}','{}');
